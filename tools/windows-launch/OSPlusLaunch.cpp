// Fixed launch entry points for UE4SS Lua on Windows and Proton.
// No shell, command strings from Lua, or dependency on a second Lua runtime.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <filesystem>
#include <limits>
#include <string>

extern "C" IMAGE_DOS_HEADER __ImageBase;

namespace {
using Path = std::filesystem::path;
using std::wstring;

struct Handle {
    HANDLE value;
    explicit Handle(HANDLE h) noexcept : value(h) {}
    ~Handle() { if (*this) CloseHandle(value); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    explicit operator bool() const noexcept { return value && value != INVALID_HANDLE_VALUE; }
};

bool same(const Path& a, const Path& b) {
    return CompareStringOrdinal(a.c_str(), -1, b.c_str(), -1, TRUE) == CSTR_EQUAL;
}

bool existsAs(const Path& path, bool directory) {
    const DWORD bits = GetFileAttributesW(path.c_str());
    return bits != INVALID_FILE_ATTRIBUTES && !(bits & FILE_ATTRIBUTE_REPARSE_POINT)
        && ((bits & FILE_ATTRIBUTE_DIRECTORY) != 0) == directory;
}

bool ensureDirectory(const Path& path) {
    return (CreateDirectoryW(path.c_str(), nullptr) || GetLastError() == ERROR_ALREADY_EXISTS)
        && existsAs(path, true);
}

Path profile() {
    wstring value(32768, L'\0');
    const DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA", value.data(), static_cast<DWORD>(value.size()));
    if (!n || n >= value.size()) return {};
    value.resize(n);
    Path root(value);
    if (!root.is_absolute()) return {};
    root /= L"OSPlus";
    return ensureDirectory(root) ? root : Path{};
}

// Resolve relative to the loaded module, regardless of UE4SS's current directory.
struct Layout {
    Path sidecar, mods, bin;
    bool resolve() {
        wstring name(32768, L'\0');
        const auto module = reinterpret_cast<HMODULE>(&__ImageBase);
        const DWORD n = GetModuleFileNameW(module, name.data(), static_cast<DWORD>(name.size()));
        if (!n || n >= name.size()) return false;
        name.resize(n);
        const Path file = Path(name).lexically_normal();
        sidecar = file.parent_path();
        const Path base = sidecar.parent_path();
        mods = base.parent_path();
        bin = mods.parent_path();
        if (same(bin.filename(), L"ue4ss")) {
            if (!existsAs(bin, true)) return false;
            bin = bin.parent_path();
        }
        return file.is_absolute() && same(file.filename(), L"OSPlusLaunch.dll")
            && same(sidecar.filename(), L"sidecar") && same(base.filename(), L"OSPlus")
            && same(mods.filename(), L"Mods") && same(bin.filename(), L"Win64")
            && existsAs(sidecar, true) && existsAs(base, true) && existsAs(mods, true)
            && existsAs(bin / L"OmegaStrikers-Win64-Shipping.exe", false);
    }
};

// Read one bounded record. The extra byte distinguishes oversized input from
// a valid 15-digit revision. No quotes, signs, zeroes up front or whitespace.
std::string number(HANDLE file) {
    char bytes[16];
    DWORD n = 0;
    if (!ReadFile(file, bytes, sizeof bytes, &n, nullptr) || !n || n >= sizeof bytes
            || bytes[0] == '0') return {};
    for (DWORD i = 0; i < n; ++i) if (bytes[i] < '0' || bytes[i] > '9') return {};
    return std::string(bytes, n);
}

// The sidecar's heartbeat remains the fallback on systems that disallow
// nested jobs. Normally its process and WebSocket end with the game, including
// a crash followed by an immediate restart. Transport manages its own lifetime.
HANDLE sidecarJob() {
    static const Handle job(CreateJobObjectW(nullptr, nullptr));
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    return job && SetInformationJobObject(job.value, JobObjectExtendedLimitInformation,
        &limits, sizeof limits) ? job.value : nullptr;
}

wstring quote(const Path& path) { return L"\"" + path.native() + L"\""; }

DWORD launch(const Path& exe, const wstring& arguments, HANDLE job) {
    if (!existsAs(exe, false)) return 0;
    wstring line = quote(exe) + arguments;
    const Path cwd = exe.parent_path();
    STARTUPINFOW startup{};
    startup.cb = sizeof startup;
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(exe.c_str(), line.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
            nullptr, cwd.c_str(), &startup, &process)) return 0;
    if (job) AssignProcessToJobObject(job, process.hProcess);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return process.dwProcessId;
}

bool running(const std::string& pid, const Path& exe) {
    if (pid.empty()) return false;
    const auto value = std::stoull(pid);
    if (value > std::numeric_limits<DWORD>::max()) return false;
    const Handle process(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE,
        static_cast<DWORD>(value)));
    wstring name(32768, L'\0');
    auto n = static_cast<DWORD>(name.size());
    if (!process || !QueryFullProcessImageNameW(process.value, 0, name.data(), &n)) return false;
    name.resize(n);
    return same(Path(name).lexically_normal(), exe) && WaitForSingleObject(process.value, 0) == WAIT_TIMEOUT;
}

bool startSidecar() {
    Layout paths;
    if (!paths.resolve()) return false;
    const Path data = profile();
    if (data.empty()) return false;
    const Path exe = paths.sidecar / L"OSPlus.exe";
    // A PID is a hint only. Check the exact executable, never terminate other
    // processes by name. Serialize duplicate startup requests through this file.
    const Handle pid(CreateFileW((data / L"sidecar.pid").c_str(), GENERIC_READ | GENERIC_WRITE, 0,
        nullptr, OPEN_ALWAYS, FILE_FLAG_OPEN_REPARSE_POINT, nullptr));
    BY_HANDLE_FILE_INFORMATION info{};
    if (!pid || !GetFileInformationByHandle(pid.value, &info) || info.nNumberOfLinks != 1
            || (info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) return false;
    if (running(number(pid.value), exe)) return true;
    if (!SetFilePointerEx(pid.value, {}, nullptr, FILE_BEGIN) || !SetEndOfFile(pid.value)) return false;
    const DWORD child = launch(exe, L"", sidecarJob());
    if (!child) return false;
    const auto bytes = std::to_string(child);
    DWORD written = 0;
    // A launched child already has a heartbeat even if the PID write fails.
    WriteFile(pid.value, bytes.data(), static_cast<DWORD>(bytes.size()), &written, nullptr);
    return true;
}

bool startPractice() {
    Layout paths;
    if (!paths.resolve()) return false;
    const Path data = profile();
    if (data.empty()) return false;
    const Path dir = data / L"PartyPractice";
    const Path mod = paths.mods / L"OSPlusPartyPractice";
    const Path native = mod / L"native";
    const Path steam = paths.bin.parent_path().parent_path().parent_path()
        / L"Engine/Binaries/ThirdParty/Steamworks/Steamv153/Win64/steam_api64.dll";
    if (!existsAs(dir, true) || !existsAs(mod, true) || !existsAs(native, true)
            || !existsAs(native / L"steam_appid.txt", false) || !existsAs(steam, false)) return false;
    const Path record = dir / L"launch-revision.txt";
    if (!existsAs(record, false)) return false;
    const Handle file(CreateFileW(record.c_str(), GENERIC_READ, 0, nullptr, OPEN_EXISTING,
        FILE_FLAG_OPEN_REPARSE_POINT, nullptr));
    if (!file) return false;
    const auto revision = number(file.value);
    if (revision.empty()) return false;
    const auto arguments = L" --run --dll " + quote(steam.lexically_normal())
        + L" --game-exe " + quote(paths.bin / L"OmegaStrikers-Win64-Shipping.exe")
        + L" --context " + quote(dir / L"context.txt") + L" --status " + quote(dir / L"status.txt")
        + L" --revision " + wstring(revision.begin(), revision.end());
    return launch(native / L"party_practice_transport.exe", arguments, nullptr) != 0;
}
}

// Lua calls these C functions with one true value on the stack. Returning
// one result reuses that value, zero results gives nil. Never touch the VM.
struct lua_State;
extern "C" __declspec(dllexport) int Prepare(lua_State*) noexcept {
    try {
        const auto data = profile();
        return !data.empty() && ensureDirectory(data / L"PartyPractice") ? 1 : 0;
    } catch (...) { return 0; }
}
extern "C" __declspec(dllexport) int StartSidecar(lua_State*) noexcept {
    try { return startSidecar() ? 1 : 0; } catch (...) { return 0; }
}
extern "C" __declspec(dllexport) int StartPractice(lua_State*) noexcept {
    try { return startPractice() ? 1 : 0; } catch (...) { return 0; }
}
