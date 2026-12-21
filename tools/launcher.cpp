#include <windows.h>
#include <cstdio>
#include <string>
#include <vector>

int wmain(int argc, wchar_t** argv) {
    wchar_t path[32768];
    DWORD len = GetModuleFileNameW(nullptr, path, 32768);
    if (!len || len >= 32768) return 1;
    std::wstring root(path, len);
    root.resize(root.find_last_of(L'\\'));
    std::wstring dll = root + L"\\_internal\\python311.dll";
    HMODULE runtime = LoadLibraryExW(dll.c_str(), nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    auto run = runtime ? reinterpret_cast<int (*)(int,wchar_t**)>(
        GetProcAddress(runtime, "Py_Main")) : nullptr;
    if (!run) {
        fwprintf(stderr,L"Cannot load %ls. Extract the complete release archive.\n",dll.c_str());
        return 2;
    }
    std::wstring module = L"spire_client";
    int first = 1;
    if (argc > 1 && !wcscmp(argv[1], L"--backend")) { module=L"mobile"; first++; }
    else if (argc > 1 && !wcscmp(argv[1], L"--cpu-advisor")) { module=L"cpu_bridge"; first++; }
    else if (argc > 1 && !wcscmp(argv[1], L"--journal")) { module=L"journal"; first++; }
    else if (argc > 1 && !wcscmp(argv[1], L"--self-test")) { module=L"smoke"; first++; }
    else if (argc > 1 && !wcscmp(argv[1], L"--diagnostics")) { module=L"diagnostics"; first++; }
    else SetConsoleTitleW(L"Spire Terminal");
    std::vector<std::wstring> args = {path,L"-I",L"-B",L"-X",L"utf8",L"-m",module};
    for (int i=first;i<argc;i++) args.emplace_back(argv[i]);
    std::vector<wchar_t*> ptrs;
    for (auto& arg:args) ptrs.push_back(arg.data());
    ptrs.push_back(nullptr);
    return run(static_cast<int>(args.size()),ptrs.data());
}
