// Console-subsystem test double. CREATE_NO_WINDOW can still provide console I/O
// (GetConsoleProcessList may include this PID), but must not create a window.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>

int wmain(int argc, wchar_t** argv) {
    wchar_t cwd[32768]{};
    if (!GetCurrentDirectoryW(static_cast<DWORD>(sizeof cwd / sizeof *cwd), cwd)) return 1;
    // The test host itself has no visible window. Also reject accidentally
    // sharing its console, which could mask a missing CREATE_NO_WINDOW flag.
    DWORD pids[2]{};
    const bool shared = GetConsoleProcessList(pids, 2) > 1;
    std::wstring report = GetConsoleWindow() || shared ? L"window-or-shared\n" : L"no-window\n";
    report += cwd;
    for (int i = 0; i < argc; ++i) {
        report += L'\n';
        report += argv[i];
    }
    const auto name = std::to_wstring(GetCurrentProcessId());
    const auto pending = name + L".pending";
    HANDLE file = CreateFileW(pending.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, 0, nullptr);
    if (file == INVALID_HANDLE_VALUE) return 2;
    DWORD written = 0;
    const auto bytes = static_cast<DWORD>(report.size() * sizeof(wchar_t));
    const bool ok = WriteFile(file, report.c_str(), bytes, &written, nullptr) && written == bytes;
    CloseHandle(file);
    if (!ok || !MoveFileW(pending.c_str(), (name + L".report").c_str())) return 3;
    // Hold the sidecar open for duplicate-start and host-exit tests.
    if (argc == 1) {
        for (int i = 0; i < 1000 && GetFileAttributesW(L"release") == INVALID_FILE_ATTRIBUTES; ++i) Sleep(10);
    }
    return 0;
}
