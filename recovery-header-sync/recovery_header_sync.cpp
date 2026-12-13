// SPDX-License-Identifier: Apache-2.0
// Non-A/B test OTA preflight: inspect recognized recovery, never write its partition.
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <limits.h>
#include <linux/fs.h>
#include <openssl/sha.h>
#include <stdexcept>
#include <string>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace {
constexpr uint64_t kPartitionBytes = 47185920;
constexpr char kByName[] = "/dev/block/platform/13500000.dwmmc0/by-name/recovery";
constexpr char kBlock[] = "/dev/block/mmcblk0p16";
// Exact identities of the supported 3.7.1_12 images, excluding
// only OS/SPL bytes 44..47. Kernel, ramdisk, DTBO and trailer remain guarded.
struct KnownRecovery { size_t bytes; const char* identity; };
constexpr KnownRecovery kKnownRecoveries[] = {
    {38979600, "0c641ba8f29bd9a4063cf9e8670dfc84124bc926f7bead643977685827306cc6"},
    {38981648, "d8878895ec55959e9f3697c1ee3e8a983e304067a2cde26baa51d00fe664b751"},
    {40275984, "5eb6d0f8fbb75f08d7156d3de1118fc429eff44543fd61e6a7c1b8c99dc21239"},
    // Owner-approved 2026-11-21 (choice a): crypto script accepts a system patch
    // month newer than the fixed header month; kernel and DTBO unchanged.
    {40271888, "01e34bd1051135bf4b7e8a024bf28f70499f742cdc842d8434ee2037cf59c8e3"},
    // Owner-approved 2026-11-21: TWRP fstab without /product and ABGR colour
    // (recovery 33875693...); kernel, DTBO and header word unchanged.
    {40271888, "de91185c3dbbed822612c5478780aa0bd4cb1c77c0b20c42e29cd0301b3b65bb"},
};
constexpr char kStatus[] = "/tmp/gta3xlwifi-recovery-header.status";

struct Fd {
    int value;
    explicit Fd(int fd) : value(fd) {}
    ~Fd() { if (value >= 0) close(value); }
    Fd(const Fd&) = delete;
    Fd& operator=(const Fd&) = delete;
};
void Require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}
void Read(int fd, void* data, size_t n, off_t offset) {
    size_t done = 0;
    while (done < n) {
        ssize_t rc = pread(fd, static_cast<char*>(data) + done, n - done, offset + done);
        if (rc < 0 && errno == EINTR) continue;
        Require(rc > 0, "Cannot read RECOVERY");
        done += static_cast<size_t>(rc);
    }
}
void Write(int fd, const void* data, size_t n, off_t offset) {
    size_t done = 0;
    while (done < n) {
        ssize_t rc = pwrite(fd, static_cast<const char*>(data) + done, n - done, offset + done);
        if (rc < 0 && errno == EINTR) continue;
        Require(rc > 0, "Cannot write RECOVERY header");
        done += static_cast<size_t>(rc);
    }
}
uint32_t Word(const std::array<uint8_t, 512>& page) {
    return uint32_t(page[44]) | uint32_t(page[45]) << 8 |
           uint32_t(page[46]) << 16 | uint32_t(page[47]) << 24;
}
std::string Identity(int fd, size_t image_bytes) {
    SHA256_CTX ctx;
    Require(SHA256_Init(&ctx) == 1, "SHA-256 initialization failed");
    std::array<uint8_t, 65536> chunk;
    for (size_t offset = 0; offset < image_bytes;) {
        size_t n = std::min(chunk.size(), image_bytes - offset);
        Read(fd, chunk.data(), n, offset);
        if (offset == 0) std::memset(chunk.data() + 44, 0, 4);
        Require(SHA256_Update(&ctx, chunk.data(), n) == 1, "SHA-256 update failed");
        offset += n;
    }
    std::array<uint8_t, SHA256_DIGEST_LENGTH> digest;
    Require(SHA256_Final(digest.data(), &ctx) == 1, "SHA-256 finalization failed");
    char text[SHA256_DIGEST_LENGTH * 2 + 1];
    for (size_t i = 0; i < digest.size(); ++i) std::snprintf(text + 2 * i, 3, "%02x", digest[i]);
    return text;
}
void Status(const char* path, const char* result) {
    Fd fd(open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600));
    Require(fd.value >= 0, "Cannot create temporary recovery status");
    std::string contents = std::string("result=") + result + "\n";
    Write(fd.value, contents.data(), contents.size(), 0);
    Require(fsync(fd.value) == 0, "Cannot synchronize temporary status");
}
void ValidateWord(uint32_t word) {
    Require((word >> 11) == (17U << 14), "Target must use the actual Android 17 boot-header version");
    Require((word & 15) >= 1 && (word & 15) <= 12 && ((word >> 4) & 127) >= 20,
            "Invalid recovery patch level");
}
}  // namespace

int main(int argc, char** argv) {
    try {
        Require(argc >= 3, "Usage: recovery-header-sync --preflight OS_WORD");
        Require(std::strcmp(argv[1], "--preflight") == 0, "Only read-only preflight is supported");
        errno = 0;
        char* end = nullptr;
        unsigned long value = std::strtoul(argv[2], &end, 0);
        Require(errno == 0 && end != argv[2] && *end == '\0' && value <= UINT32_MAX,
                "Invalid target OS word");
        uint32_t target = static_cast<uint32_t>(value);
        ValidateWord(target);
        const char* path = kBlock;
        const char* status = kStatus;
        bool test = false;
#ifdef RECOVERY_HEADER_SYNC_HOST_TEST
        if (argc == 7 && std::strcmp(argv[3], "--test-image") == 0 &&
            std::strcmp(argv[5], "--status-file") == 0) {
            test = true;
            path = argv[4];
            status = argv[6];
        }
#endif
        Require(argc == 3 || test, "Unexpected arguments");
        if (!test) {
            char canonical[PATH_MAX];
            Require(realpath(kByName, canonical) != nullptr && std::strcmp(canonical, kBlock) == 0,
                    "Unexpected RECOVERY partition path");
        }
        Fd fd(open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
        Require(fd.value >= 0, "Cannot open RECOVERY for read-only preflight");
        Require(flock(fd.value, LOCK_SH) == 0, "Cannot lock RECOVERY");
        struct stat st;
        Require(fstat(fd.value, &st) == 0, "Cannot inspect RECOVERY");
        uint64_t bytes = 0;
        if (test) {
            Require(S_ISREG(st.st_mode), "Test input must be a regular file");
            bytes = st.st_size;
        } else {
            Require(S_ISBLK(st.st_mode), "RECOVERY is not a block device");
            Require(ioctl(fd.value, BLKGETSIZE64, &bytes) == 0, "Cannot inspect RECOVERY size");
        }
        Require(bytes == kPartitionBytes, "Unexpected RECOVERY partition size");
        std::array<uint8_t, 512> original;
        Read(fd.value, original.data(), original.size(), 0);
        const KnownRecovery* recognized = nullptr;
        if (std::memcmp(original.data(), "ANDROID!", 8) == 0) {
            for (const auto& candidate : kKnownRecoveries) {
                if (Identity(fd.value, candidate.bytes) == candidate.identity) {
                    recognized = &candidate;
                    break;
                }
            }
        }
        Require(recognized != nullptr, "Unrecognized recovery: installation is blocked");
        uint32_t current = Word(original);
        if (current != target) {
            Status(status, "mismatch");
            throw std::runtime_error("Recovery OS/SPL does not match this Android 17 target; no recovery change is performed");
        }
        ValidateWord(current);
        std::array<uint8_t, 512> latest;
        Read(fd.value, latest.data(), latest.size(), 0);
        Require(latest == original, "Recovery header changed during preflight");
        Status(status, "matching");
        std::puts("Recognized recovery and target OS/SPL match; partition remains unchanged. This is not FBE runtime proof.");
        return 0;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "Read-only recovery preflight failed: %s\n", error.what());
        return 1;
    }
}
