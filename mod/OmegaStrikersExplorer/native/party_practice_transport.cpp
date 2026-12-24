// OSPlus Practice transport. Solo mode observes the game's local listener only.
// The native group ID is a shared capability for trusted parties; HMAC
// does not prove ownership of a Prometheus account against a dishonest member.
// Steam authenticates transport identities. No tickets or identities are made up.
// All gameplay bytes stay native UDP/Steam messages, never Lua or file IPC.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define _CRT_SECURE_NO_WARNINGS
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <tlhelp32.h>
#include <iphlpapi.h>
#include <bcrypt.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cwctype>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "steam/steam_api_flat.h"
#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "iphlpapi.lib")
#pragma comment(lib, "bcrypt.lib")

namespace
{
using Clock = std::chrono::steady_clock;
using Stamp = Clock::time_point;
constexpr AppId_t AppId = 1869590;
constexpr int VirtualPort = 287;
constexpr int MaxPacket = 4096;
constexpr int Batch = 32;
constexpr char Protocol[] = "osplus-party-practice-2";
constexpr char DllHash[] = "4df999c0c8cb12589f0864d52be5d4c775577aeb27fee28b49b188f9ba083eea";
struct Failure : std::runtime_error { explicit Failure(const char* Code) : std::runtime_error(Code) {} };
void Require(bool Good, const char* Code) { if (!Good) throw Failure(Code); }
long long UnixNow() { return std::chrono::duration_cast<std::chrono::seconds>(std::chrono::system_clock::now().time_since_epoch()).count(); }
long long AgeMs(Stamp At) { return std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - At).count(); }
std::string Hex(const unsigned char* Data, size_t Size)
{
    constexpr char Digits[] = "0123456789abcdef";
    std::string Out(Size * 2, '0');
    for (size_t I = 0; I < Size; ++I) { Out[I * 2] = Digits[Data[I] >> 4]; Out[I * 2 + 1] = Digits[Data[I] & 15]; }
    return Out;
}
std::string Digest(const std::string& Data, const std::string& Key = {})
{
    BCRYPT_ALG_HANDLE Algorithm = nullptr;
    Require(BCryptOpenAlgorithmProvider(&Algorithm, BCRYPT_SHA256_ALGORITHM, nullptr,
        Key.empty() ? 0 : BCRYPT_ALG_HANDLE_HMAC_FLAG) >= 0, "crypto_open");
    std::array<unsigned char, 32> Hash{};
    const NTSTATUS Result = BCryptHash(Algorithm,
        Key.empty() ? nullptr : reinterpret_cast<PUCHAR>(const_cast<char*>(Key.data())), static_cast<ULONG>(Key.size()),
        reinterpret_cast<PUCHAR>(const_cast<char*>(Data.data())), static_cast<ULONG>(Data.size()), Hash.data(), static_cast<ULONG>(Hash.size()));
    BCryptCloseAlgorithmProvider(Algorithm, 0);
    Require(Result >= 0, "crypto_hash");
    return Hex(Hash.data(), Hash.size());
}
bool EqualMac(const std::string& A, const std::string& B)
{
    if (A.size() != 64 || B.size() != 64) return false;
    unsigned char Difference = 0;
    for (size_t I = 0; I < A.size(); ++I) Difference |= static_cast<unsigned char>(A[I] ^ B[I]);
    return Difference == 0;
}
std::string Nonce()
{
    std::array<unsigned char, 16> Bytes{};
    Require(BCryptGenRandom(nullptr, Bytes.data(), static_cast<ULONG>(Bytes.size()), BCRYPT_USE_SYSTEM_PREFERRED_RNG) >= 0, "crypto_random");
    return Hex(Bytes.data(), Bytes.size());
}
std::string ReadFile(const std::filesystem::path& Path, size_t Limit)
{
    std::ifstream Stream(Path, std::ios::binary | std::ios::ate);
    Require(Stream.good(), "file_unavailable");
    const auto Length = Stream.tellg();
    Require(Length >= 0 && static_cast<unsigned long long>(Length) <= Limit, "file_size");
    std::string Data(static_cast<size_t>(Length), '\0');
    Stream.seekg(0);
    Stream.read(Data.data(), static_cast<std::streamsize>(Data.size()));
    Require(Stream.good() || (Stream.eof() && Stream.gcount() == static_cast<std::streamsize>(Data.size())), "file_read");
    return Data;
}
// Audited failure and locked-reader control: docs/learnings/party-practice-shipping-code-boundaries.md.
constexpr long long StatusConflictLimitMs = 6000; // Exceeds the Lua status freshness window (5s).
struct AtomicStatusResult
{
    DWORD Error = ERROR_SUCCESS;
    const char* Code = "none";
};
AtomicStatusResult TryAtomicStatus(const std::filesystem::path& Path, const std::string& Data)
{
    Require(Data.size() <= 8192, "status_size");
    const auto Temporary = Path.wstring() + L".tmp." + std::to_wstring(GetCurrentProcessId());
    struct TemporaryFile
    {
        std::wstring Path;
        HANDLE Handle = INVALID_HANDLE_VALUE;
        ~TemporaryFile() { if (Handle != INVALID_HANDLE_VALUE) CloseHandle(Handle); DeleteFileW(Path.c_str()); }
    } File{Temporary};
    File.Handle = CreateFileW(Temporary.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (File.Handle == INVALID_HANDLE_VALUE) return {GetLastError(), "status_open"};
    DWORD Written = 0;
    if (!WriteFile(File.Handle, Data.data(), static_cast<DWORD>(Data.size()), &Written, nullptr))
        return {GetLastError(), "status_write"};
    if (Written != Data.size()) return {ERROR_WRITE_FAULT, "status_write"};
    if (!CloseHandle(File.Handle)) return {GetLastError(), "status_close"};
    File.Handle = INVALID_HANDLE_VALUE;
    if (!MoveFileExW(Temporary.c_str(), Path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
        return {GetLastError(), "status_replace"};
    return {};
}
class StatusPublisher
{
    std::optional<Stamp> BlockedSince;
public:
    unsigned long long Retries = 0;
    DWORD LastError = ERROR_SUCCESS;
    bool Publish(const std::filesystem::path& Path, const std::string& Data, Stamp Now = Clock::now())
    {
        const auto Result = TryAtomicStatus(Path, Data);
        if (Result.Error == ERROR_SUCCESS) { BlockedSince.reset(); return true; }
        LastError = Result.Error;
        // Windows readers commonly omit FILE_SHARE_DELETE. MoveFileEx can then
        // report sharing/lock violations or access denied; an actual permission
        // problem is still bounded by the same deadline, never ignored forever.
        Require(Result.Error == ERROR_SHARING_VIOLATION || Result.Error == ERROR_LOCK_VIOLATION
            || Result.Error == ERROR_ACCESS_DENIED, Result.Code);
        ++Retries;
        if (!BlockedSince) BlockedSince = Now;
        Require(std::chrono::duration_cast<std::chrono::milliseconds>(Now - *BlockedSince).count()
            < StatusConflictLimitMs, "status_publish_timeout");
        return false;
    }
    void BeginFinalWindow() { BlockedSince.reset(); }
};
template<typename Write>
bool PublishFinalStatus(StatusPublisher& Publisher, Write&& Attempt)
{
    Publisher.BeginFinalWindow();
    const auto Since = Clock::now();
    try
    {
        do
        {
            if (Attempt()) return true;
            std::this_thread::sleep_for(std::chrono::milliseconds(50));
        } while (AgeMs(Since) < 2000);
    }
    catch (...) {}
    return false;
}
unsigned long long Number(const std::string& Text)
{
    Require(!Text.empty() && Text.size() <= 20 && Text.find_first_not_of("0123456789") == std::string::npos, "invalid_number");
    size_t Used = 0;
    unsigned long long Result = 0;
    try { Result = std::stoull(Text, &Used); } catch (...) { throw Failure("invalid_number"); }
    Require(Used == Text.size(), "invalid_number");
    return Result;
}
bool Token(const std::string& Text)
{
    return !Text.empty() && Text.size() <= 160 && Text.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_:.") == std::string::npos;
}
bool LowerHex(const std::string& Text, size_t Size)
{
    return Text.size() == Size && Text.find_first_not_of("0123456789abcdef") == std::string::npos;
}
struct Context
{
    unsigned long long Revision = 0;
    long long Heartbeat = 0;
    std::string Group, Leader, Local, Steam, Stage, ExcludeSession = "0";
    std::set<std::string> Members;
    bool RequestHost = false;
    unsigned short HostPort = 0;
    bool IsLeader() const { return Leader == Local; }
    bool IsSolo() const { return IsLeader() && Members.size() == 1; }
};
Context ParseContext(std::string Data)
{
    Require(Data.size() <= 8192 && Data.find('\0') == std::string::npos, "context_size");
    Require(MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, Data.data(), static_cast<int>(Data.size()), nullptr, 0) > 0, "context_utf8");
    if (Data.compare(0, 3, "\xef\xbb\xbf") == 0) Data.erase(0, 3);
    std::map<std::string, std::string> Fields;
    std::istringstream Lines(Data);
    std::string Line;
    while (std::getline(Lines, Line))
    {
        if (!Line.empty() && Line.back() == '\r') Line.pop_back();
        if (Line.empty()) continue;
        const auto Split = Line.find('=');
        Require(Split != std::string::npos && Split > 0 && Line.size() <= 512, "context_line");
        Require(Fields.emplace(Line.substr(0, Split), Line.substr(Split + 1)).second, "context_duplicate_key");
    }
    auto Field = [&](const char* Key) -> std::string { const auto It = Fields.find(Key); Require(It != Fields.end(), "context_missing_key"); return It->second; };
    Require(Field("version") == "1", "context_version");
    Context C;
    C.Revision = Number(Field("revision"));
    const auto Heartbeat = Number(Field("heartbeat"));
    Require(Heartbeat <= 0x7fffffffffffffffull, "context_time");
    C.Heartbeat = static_cast<long long>(Heartbeat);
    C.Group = Field("group_id"); C.Leader = Field("leader_player_id"); C.Local = Field("local_player_id"); C.Steam = Field("local_steam_id");
    Require(Token(C.Group) && Token(C.Leader) && Token(C.Local), "context_identity");
    const CSteamID SteamId(Number(C.Steam));
    Require(SteamId.IsValid() && SteamId.BIndividualAccount() && std::to_string(SteamId.ConvertToUint64()) == C.Steam, "context_steam_id");
    const auto Count = Number(Field("member_count"));
    Require(Count >= 1 && Count <= 3, "context_party_size");
    for (unsigned long long I = 1; I <= Count; ++I)
    {
        const auto Key = "member_" + std::to_string(I);
        const auto It = Fields.find(Key);
        Require(It != Fields.end() && Token(It->second) && C.Members.insert(It->second).second, "context_roster");
    }
    Require(C.Members.count(C.Local) == 1 && C.Members.count(C.Leader) == 1, "context_membership");
    const auto Request = Field("request_host");
    Require(Request == "0" || Request == "1", "context_request");
    C.RequestHost = Request == "1";
    Require(!C.RequestHost || C.IsLeader(), "context_not_leader");
    // A singleton leader can exercise the same native listen-server route.
    // The validated 1..3 roster and leader-only request checks still apply.
    const auto Port = Number(Field("host_port"));
    Require(Port <= 65535 && (Port == 0 || Port >= 1024), "context_port");
    C.HostPort = static_cast<unsigned short>(Port);
    C.Stage = Field("stage");
    Require(C.Stage == "home" || C.Stage == "listening" || C.Stage == "active" || C.Stage == "stopped", "context_stage");
    const auto Excluded = Fields.find("exclude_session");
    if (Excluded != Fields.end()) C.ExcludeSession = Excluded->second;
    Require(C.ExcludeSession == "0" || LowerHex(C.ExcludeSession, 32), "context_exclusion");
    return C;
}
std::optional<Context> CompletedContext(std::string Data)
{
    while (!Data.empty() && (Data.back() == '\n' || Data.back() == '\r')) Data.pop_back();
    const auto Start = Data.rfind('\n');
    const std::string Last = Data.substr(Start == std::string::npos ? 0 : Start + 1);
    if (Last != "complete=1") return std::nullopt;
    return ParseContext(Data);
}
std::optional<Context> ReadContext(const std::filesystem::path& Path)
{
    // Lua writes a whole record ending in this sentinel. A concurrent truncation
    // or partial write is ignored only while the last valid heartbeat is fresh.
    std::string Data;
    try { Data = ReadFile(Path, 8192); }
    catch (const Failure& Problem)
    {
        const std::string Code = Problem.what();
        if (Code == "file_unavailable" || Code == "file_read") return std::nullopt;
        throw;
    }
    return CompletedContext(std::move(Data));
}
void Fresh(const Context& C)
{
    const auto Age = UnixNow() - C.Heartbeat;
    Require(Age >= -2 && Age <= 5, "context_stale");
}
bool SameParty(const Context& A, const Context& B)
{
    return A.Group == B.Group && A.Leader == B.Leader && A.Local == B.Local && A.Steam == B.Steam
        && A.Members == B.Members && A.ExcludeSession == B.ExcludeSession;
}
std::string Claim(const Context& C, const std::string& Session, uint64 Steam, const std::string& Player)
{
    return Digest(std::string(Protocol) + "\nmember\n" + Session + "\n" + std::to_string(Steam) + "\n" + Player, C.Group);
}
// Steam makes lobby metadata searchable. Never advertise raw Steam or game
// identities here. The players already have the roster from their native party.
std::string PlayerTag(const Context& C, const std::string& Session, const std::string& Player)
{
    return Digest(std::string(Protocol) + "\nplayer\n" + Session + "\n" + Player, C.Group);
}
std::string HostTag(const Context& C, const std::string& Session, uint64 Steam)
{
    return Digest(std::string(Protocol) + "\nhost\n" + Session + "\n" + std::to_string(Steam), C.Group);
}
std::string LobbyClaim(const Context& C, const std::string& Session, const std::string& Host)
{
    return Digest(std::string(Protocol) + "\nlobby\n" + Session + "\n" + Host + "\n" + C.Leader, C.Group);
}
struct LobbyMetadata
{
    std::string ProtocolName, Group, Host, Session, Mac;
};
struct LobbyCandidate { std::string Host, Session; };
std::optional<LobbyCandidate> ValidateLobbyMetadata(const Context& C, const std::string& GroupHash, const LobbyMetadata& Data)
{
    if (Data.ProtocolName != Protocol || Data.Group != GroupHash || !LowerHex(Data.Host, 64)
        || !LowerHex(Data.Session, 32) || Data.Session == C.ExcludeSession) return std::nullopt;
    if (!EqualMac(Data.Mac, LobbyClaim(C, Data.Session, Data.Host))) return std::nullopt;
    return LobbyCandidate{Data.Host, Data.Session};
}
template<typename ReadOwner>
uint64 ValidateJoinedOwner(const Context& C, const LobbyCandidate& Candidate, const LobbyCandidate& Expected, bool Joined, ReadOwner&& Owner)
{
    // Steamv153 GetLobbyOwner requires membership. Search results only permit
    // candidate metadata checks; authenticated owner equality follows LobbyEnter.
    // Source boundary: docs/learnings/party-practice-shipping-code-boundaries.md.
    if (!Joined || Candidate.Host != Expected.Host || Candidate.Session != Expected.Session) return 0;
    const uint64 Id = Owner();
    if (!CSteamID(Id).IsValid() || !CSteamID(Id).BIndividualAccount()) return 0;
    return EqualMac(Candidate.Host, HostTag(C, Candidate.Session, Id)) ? Id : 0;
}

#define STEAM_FUNCTIONS(X) \
    X(SteamAPI_Init) X(SteamAPI_Shutdown) X(SteamAPI_RunCallbacks) \
    X(SteamAPI_SteamUser_v021) X(SteamAPI_ISteamUser_BLoggedOn) X(SteamAPI_ISteamUser_GetSteamID) \
    X(SteamAPI_SteamUtils_v010) X(SteamAPI_ISteamUtils_GetAppID) X(SteamAPI_ISteamUtils_IsAPICallCompleted) X(SteamAPI_ISteamUtils_GetAPICallResult) \
    X(SteamAPI_SteamMatchmaking_v009) X(SteamAPI_ISteamMatchmaking_RequestLobbyList) \
    X(SteamAPI_ISteamMatchmaking_AddRequestLobbyListStringFilter) X(SteamAPI_ISteamMatchmaking_AddRequestLobbyListDistanceFilter) \
    X(SteamAPI_ISteamMatchmaking_AddRequestLobbyListResultCountFilter) X(SteamAPI_ISteamMatchmaking_GetLobbyByIndex) \
    X(SteamAPI_ISteamMatchmaking_CreateLobby) X(SteamAPI_ISteamMatchmaking_JoinLobby) X(SteamAPI_ISteamMatchmaking_LeaveLobby) \
    X(SteamAPI_ISteamMatchmaking_GetNumLobbyMembers) X(SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex) \
    X(SteamAPI_ISteamMatchmaking_GetLobbyData) X(SteamAPI_ISteamMatchmaking_SetLobbyData) \
    X(SteamAPI_ISteamMatchmaking_GetLobbyMemberData) X(SteamAPI_ISteamMatchmaking_SetLobbyMemberData) \
    X(SteamAPI_ISteamMatchmaking_GetLobbyOwner) X(SteamAPI_ISteamMatchmaking_SetLobbyJoinable) \
    X(SteamAPI_SteamNetworkingUtils_SteamAPI_v004) X(SteamAPI_ISteamNetworkingUtils_InitRelayNetworkAccess) \
    X(SteamAPI_ISteamNetworkingUtils_GetRelayNetworkStatus) X(SteamAPI_ISteamNetworkingUtils_SetGlobalCallback_SteamNetConnectionStatusChanged) \
    X(SteamAPI_SteamNetworkingSockets_SteamAPI_v012) X(SteamAPI_ISteamNetworkingSockets_RunCallbacks) X(SteamAPI_ISteamNetworkingSockets_InitAuthentication) \
    X(SteamAPI_ISteamNetworkingSockets_GetAuthenticationStatus) X(SteamAPI_ISteamNetworkingSockets_CreateListenSocketP2P) \
    X(SteamAPI_ISteamNetworkingSockets_ConnectP2P) X(SteamAPI_ISteamNetworkingSockets_AcceptConnection) \
    X(SteamAPI_ISteamNetworkingSockets_CloseConnection) X(SteamAPI_ISteamNetworkingSockets_CloseListenSocket) \
    X(SteamAPI_ISteamNetworkingSockets_GetConnectionInfo) X(SteamAPI_ISteamNetworkingSockets_GetIdentity) X(SteamAPI_ISteamNetworkingSockets_SendMessageToConnection) \
    X(SteamAPI_ISteamNetworkingSockets_ReceiveMessagesOnConnection) X(SteamAPI_SteamNetworkingMessage_t_Release)
struct Steam
{
    HMODULE Module = nullptr;
    bool Initialized = false;
#define DECLARE(Name) decltype(&Name) Name = nullptr;
    STEAM_FUNCTIONS(DECLARE)
#undef DECLARE
    ISteamUser* User = nullptr;
    ISteamUtils* Utils = nullptr;
    ISteamMatchmaking* Match = nullptr;
    ISteamNetworkingUtils* Network = nullptr;
    ISteamNetworkingSockets* Sockets = nullptr;
    void Load(const std::filesystem::path& Dll)
    {
        Require(Dll.is_absolute() && Dll.filename() == L"steam_api64.dll", "dll_path");
        Require(Digest(ReadFile(Dll, 16 * 1024 * 1024)) == DllHash, "dll_hash");
        Module = LoadLibraryExW(Dll.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
        Require(Module != nullptr, "dll_load");
#define RESOLVE(Name) Name = reinterpret_cast<decltype(Name)>(GetProcAddress(Module, #Name)); Require(Name != nullptr, "dll_export");
        STEAM_FUNCTIONS(RESOLVE)
#undef RESOLVE
        Initialized = SteamAPI_Init();
        Require(Initialized, "steam_init");
        User = SteamAPI_SteamUser_v021(); Utils = SteamAPI_SteamUtils_v010(); Match = SteamAPI_SteamMatchmaking_v009();
        Network = SteamAPI_SteamNetworkingUtils_SteamAPI_v004(); Sockets = SteamAPI_SteamNetworkingSockets_SteamAPI_v012();
        Require(User && Utils && Match && Network && Sockets, "steam_interfaces");
    }
    void Check(const Context& C)
    {
        Require(SteamAPI_ISteamUser_BLoggedOn(User), "steam_logged_out");
        Require(SteamAPI_ISteamUtils_GetAppID(Utils) == AppId, "steam_app");
        Require(SteamAPI_ISteamUser_GetSteamID(User) == Number(C.Steam), "steam_identity_mismatch");
    }
    template<class T> bool Result(SteamAPICall_t Call, T& Value)
    {
        bool Failed = false;
        const bool Complete = SteamAPI_ISteamUtils_IsAPICallCompleted(Utils, Call, &Failed);
        Require(!Failed, "steam_async_failed");
        if (!Complete) return false;
        Require(SteamAPI_ISteamUtils_GetAPICallResult(Utils, Call, &Value, sizeof(T), T::k_iCallback, &Failed) && !Failed, "steam_async_result");
        return true;
    }
    void Close()
    {
        if (Initialized) { SteamAPI_Shutdown(); Initialized = false; }
        if (Module) { FreeLibrary(Module); Module = nullptr; }
    }
    ~Steam() { Close(); }
};

struct GameProcess
{
    HANDLE Handle = nullptr;
    DWORD Pid = 0;
    void Find(const std::filesystem::path& Expected)
    {
        Require(Expected.is_absolute() && std::filesystem::is_regular_file(Expected), "game_path");
        const auto Normal = Expected.lexically_normal().make_preferred().wstring();
        HANDLE Snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        Require(Snapshot != INVALID_HANDLE_VALUE, "process_snapshot");
        PROCESSENTRY32W Entry{}; Entry.dwSize = sizeof(Entry);
        unsigned Matches = 0;
        if (Process32FirstW(Snapshot, &Entry)) do
        {
            HANDLE Candidate = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, Entry.th32ProcessID);
            if (!Candidate) continue;
            wchar_t Name[32768]; DWORD Length = static_cast<DWORD>(std::size(Name));
            const bool Read = QueryFullProcessImageNameW(Candidate, 0, Name, &Length) != FALSE;
            const auto Actual = Read ? std::filesystem::path(std::wstring(Name, Length)).lexically_normal().make_preferred().wstring() : std::wstring{};
            if (Read && CompareStringOrdinal(Actual.c_str(), -1, Normal.c_str(), -1, TRUE) == CSTR_EQUAL)
            {
                ++Matches;
                if (!Handle) { Handle = Candidate; Pid = Entry.th32ProcessID; Candidate = nullptr; }
            }
            if (Candidate) CloseHandle(Candidate);
        } while (Process32NextW(Snapshot, &Entry));
        CloseHandle(Snapshot);
        Require(Matches == 1, "game_process_not_unique");
    }
    bool Alive() const { return Handle && WaitForSingleObject(Handle, 0) == WAIT_TIMEOUT; }
    ~GameProcess() { if (Handle) CloseHandle(Handle); }
};
using Endpoint = std::pair<int, unsigned short>;
std::set<Endpoint> UdpEndpoints(DWORD Pid)
{
    std::set<Endpoint> Result;
    for (ULONG Family : {static_cast<ULONG>(AF_INET), static_cast<ULONG>(AF_INET6)})
    {
        ULONG Size = 0;
        DWORD Error = GetExtendedUdpTable(nullptr, &Size, FALSE, Family, UDP_TABLE_OWNER_PID, 0);
        Require(Error == ERROR_INSUFFICIENT_BUFFER || Error == NO_ERROR, "udp_inventory_size");
        std::vector<unsigned char> Buffer;
        for (int Attempt = 0; Attempt < 3; ++Attempt)
        {
            Require(Size >= sizeof(DWORD) && Size <= 8 * 1024 * 1024, "udp_inventory_large");
            Buffer.resize(Size);
            Error = GetExtendedUdpTable(Buffer.data(), &Size, FALSE, Family, UDP_TABLE_OWNER_PID, 0);
            if (Error != ERROR_INSUFFICIENT_BUFFER) break;
        }
        Require(Error == NO_ERROR, "udp_inventory");
        if (Family == AF_INET)
        {
            const auto* Table = reinterpret_cast<const MIB_UDPTABLE_OWNER_PID*>(Buffer.data());
            for (DWORD I = 0; I < Table->dwNumEntries; ++I)
                if (Table->table[I].dwOwningPid == Pid)
                    Result.emplace(AF_INET, ntohs(static_cast<u_short>(Table->table[I].dwLocalPort)));
        }
        else
        {
            const auto* Table = reinterpret_cast<const MIB_UDP6TABLE_OWNER_PID*>(Buffer.data());
            for (DWORD I = 0; I < Table->dwNumEntries; ++I)
                if (Table->table[I].dwOwningPid == Pid)
                    Result.emplace(AF_INET6, ntohs(static_cast<u_short>(Table->table[I].dwLocalPort)));
        }
    }
    return Result;
}
struct Udp
{
    SOCKET Socket = INVALID_SOCKET;
    unsigned short Port = 0;
    sockaddr_storage Client{};
    int ClientSize = 0;
    Udp() = default;
    Udp(const Udp&) = delete;
    Udp& operator=(const Udp&) = delete;
    Udp(Udp&& Other) noexcept : Socket(Other.Socket), Port(Other.Port), Client(Other.Client), ClientSize(Other.ClientSize) { Other.Socket = INVALID_SOCKET; }
    void Open(int Family, unsigned short GamePort = 0)
    {
        Require(Socket == INVALID_SOCKET, "udp_already_open");
        Socket = socket(Family, SOCK_DGRAM, IPPROTO_UDP);
        Require(Socket != INVALID_SOCKET, "udp_socket");
        BOOL Exclusive = TRUE;
        Require(setsockopt(Socket, SOL_SOCKET, SO_EXCLUSIVEADDRUSE, reinterpret_cast<const char*>(&Exclusive), sizeof(Exclusive)) == 0, "udp_exclusive");
        sockaddr_storage Address{}; int Length = 0;
        if (Family == AF_INET)
        {
            auto* A = reinterpret_cast<sockaddr_in*>(&Address); A->sin_family = AF_INET; A->sin_addr.s_addr = htonl(INADDR_LOOPBACK); Length = sizeof(*A);
        }
        else
        {
            auto* A = reinterpret_cast<sockaddr_in6*>(&Address); A->sin6_family = AF_INET6; A->sin6_addr = in6addr_loopback; Length = sizeof(*A);
        }
        Require(bind(Socket, reinterpret_cast<sockaddr*>(&Address), Length) == 0, "udp_bind");
        Require(getsockname(Socket, reinterpret_cast<sockaddr*>(&Address), &Length) == 0, "udp_name");
        Port = ntohs(Family == AF_INET ? reinterpret_cast<sockaddr_in*>(&Address)->sin_port : reinterpret_cast<sockaddr_in6*>(&Address)->sin6_port);
        if (GamePort)
        {
            if (Family == AF_INET) reinterpret_cast<sockaddr_in*>(&Address)->sin_port = htons(GamePort);
            else reinterpret_cast<sockaddr_in6*>(&Address)->sin6_port = htons(GamePort);
            Require(connect(Socket, reinterpret_cast<sockaddr*>(&Address), Length) == 0, "udp_connect_loopback");
        }
        u_long Nonblocking = 1;
        Require(ioctlsocket(Socket, FIONBIO, &Nonblocking) == 0, "udp_nonblocking");
    }
    ~Udp() { if (Socket != INVALID_SOCKET) closesocket(Socket); }
};
// Diagnostic-only callback evidence: docs/learnings/party-practice-shipping-code-boundaries.md.
// A keyword category is not a root-cause determination. Never publish the SDK
// debug string: it can contain identities, addresses, or other remote text.
const char* EndDebugKind(const char* Text, size_t Capacity)
{
    std::array<char, 256> Lower{};
    const size_t Count = std::min(Capacity, Lower.size() - 1);
    for (size_t I = 0; I < Count && Text[I]; ++I)
        Lower[I] = Text[I] >= 'A' && Text[I] <= 'Z' ? static_cast<char>(Text[I] + ('a' - 'A')) : Text[I];
    if (!Lower[0]) return "none";
    if (strstr(Lower.data(), "cert") || strstr(Lower.data(), "auth")) return "certificate";
    if (strstr(Lower.data(), "signal") || strstr(Lower.data(), "rendezvous")) return "signaling";
    if (strstr(Lower.data(), "relay") || strstr(Lower.data(), "sdr")) return "relay";
    if (strstr(Lower.data(), "timeout") || strstr(Lower.data(), "timed out")) return "timeout";
    if (strstr(Lower.data(), "remote closed") || strstr(Lower.data(), "closed by peer")) return "remote_closed";
    return "other";
}
bool TerminalConnectionState(ESteamNetworkingConnectionState State)
{
    return State == k_ESteamNetworkingConnectionState_ClosedByPeer || State == k_ESteamNetworkingConnectionState_ProblemDetectedLocally;
}
struct ConnectionEndEvidence
{
    bool Present = false;
    int State = 0, Reason = 0, Flags = 0;
    const char* Kind = "none";
    void Observe(const SteamNetConnectionInfo_t& Info)
    {
        if (!TerminalConnectionState(Info.m_eState)) return;
        Present = true; State = static_cast<int>(Info.m_eState); Reason = Info.m_eEndReason; Flags = Info.m_nFlags;
        Kind = EndDebugKind(Info.m_szEndDebug, sizeof(Info.m_szEndDebug));
    }
};
struct ConnectionDiagnostics
{
    unsigned long long Attempts = 0, Incoming = 0, Accepted = 0, Connected = 0, Callbacks = 0, Ends = 0;
    int LastCallbackState = 0, LastState = 0, LastAcceptResult = 0, LastFlags = 0, LastEndReason = 0;
    bool LastInfoValid = false, IdentityAvailable = false, IdentityMatchesUser = false;
    const char* EndKind = "none";
    void ObserveEnd(const ConnectionEndEvidence& End)
    {
        if (!End.Present) return;
        LastEndReason = End.Reason; EndKind = End.Kind;
    }
    void Poll(const SteamNetConnectionInfo_t* Info, const ConnectionEndEvidence& QueuedEnd)
    {
        LastInfoValid = Info != nullptr;
        if (Info) { LastState = static_cast<int>(Info->m_eState); LastFlags = Info->m_nFlags; }
        else if (QueuedEnd.Present) { LastState = QueuedEnd.State; LastFlags = QueuedEnd.Flags; }
        if (Info && TerminalConnectionState(Info->m_eState) && Info->m_eEndReason != 0)
        { ConnectionEndEvidence FreshEnd; FreshEnd.Observe(*Info); ObserveEnd(FreshEnd); }
        else if (!Info || Info->m_eState == k_ESteamNetworkingConnectionState_None || TerminalConnectionState(Info->m_eState))
            ObserveEnd(QueuedEnd);
    }
    void Identity(bool Available, const SteamNetworkingIdentity& Value, uint64 User)
    {
        IdentityAvailable = Available;
        IdentityMatchesUser = Available && User != 0 && Value.GetSteamID64() == User;
    }
};
enum class MemberState { Valid, Unavailable, Invalid };
struct MemberCheck
{
    MemberState State = MemberState::Unavailable;
    const char* Reason = "not_checked";
    std::string Player;
};
template<typename Read>
MemberCheck ValidateMemberClaim(const Context& C, const std::string& Session, uint64 SteamId, Read&& ReadValue)
{
    std::array<std::string, 3> Values;
    const char* Keys[]{"player", "nonce", "claim"};
    for (size_t I = 0; I < Values.size(); ++I)
    {
        // GetLobbyMemberData documents NULL when the member/lobby is unavailable.
        // Copy each SDK result before the next call; never treat NULL as oversize.
        const char* Value = ReadValue(Keys[I]);
        if (!Value) return {MemberState::Unavailable, "null", {}};
        const auto Size = strnlen_s(Value, 513);
        if (Size > 512) return {MemberState::Invalid, "oversized", {}};
        if (!Size) return {MemberState::Unavailable, "empty", {}};
        Values[I].assign(Value, Size);
    }
    if (Values[1] == Session && LowerHex(Values[0], 64))
    {
        for (const auto& Id : C.Members)
        {
            if (Id != C.Local && EqualMac(Values[0], PlayerTag(C, Session, Id))
                && EqualMac(Values[2], Claim(C, Session, SteamId, Id)))
                return {MemberState::Valid, "valid", Id};
        }
    }
    return {MemberState::Invalid, "claim_mismatch", {}};
}
constexpr long long MemberRetryLimitMs = 5000;
struct MemberAdmission
{
    MemberCheck Latest;
    std::optional<Stamp> MissingSince;
    Stamp NextCheck{};
    bool Due(Stamp Now) const { return Now >= NextCheck; }
    void Observe(MemberCheck Result, Stamp Now)
    {
        Latest = std::move(Result);
        NextCheck = Now + std::chrono::milliseconds(200);
        if (Latest.State == MemberState::Unavailable)
        { if (!MissingSince) MissingSince = Now; }
        else MissingSince.reset();
    }
    bool TimedOut(Stamp Now) const
    {
        return MissingSince && std::chrono::duration_cast<std::chrono::milliseconds>(Now - *MissingSince).count() >= MemberRetryLimitMs;
    }
    bool CanForward() const { return Latest.State == MemberState::Valid && !MissingSince; }
};
struct Peer
{
    HSteamNetConnection Connection = k_HSteamNetConnection_Invalid;
    uint64 SteamId = 0;
    std::string Player;
    Stamp Since = Clock::now();
    bool Accepted = false;
    bool Connected = false;
    bool Outbound = false;
    ConnectionEndEvidence QueuedEnd;
    MemberAdmission Admission;
    Udp Local;
    unsigned PacketBudget = 0;
    Stamp BudgetStart = Clock::now();
    Peer() = default;
    Peer(Peer&&) = default;
    Peer& operator=(Peer&&) = delete;
};

class Transport
{
    friend unsigned TestMemberAdmission(const Context& C);
    friend unsigned TestSoloHost(const Context& C);
    friend unsigned TestLobbyCandidates(const Context& C);
    Steam Api;
    GameProcess Game;
    Context Current, Initial;
    std::filesystem::path ContextPath, StatusPath;
    StatusPublisher Status;
    std::set<Endpoint> BeforeListen;
    std::map<HSteamNetConnection, Peer> Peers;
    std::vector<SteamNetConnectionStatusChangedCallback_t> Events;
    HSteamListenSocket Listener = k_HSteamListenSocket_Invalid;
    uint64 Lobby = 0, LobbyHost = 0;
    uint64 JoiningLobby = 0;
    std::string GroupHash, Session, ExpectedHostTag;
    std::string DiscoveryStage = "waiting";
    unsigned long long SearchCount = 0, CandidateCount = 0;
    SteamAPICall_t PendingCall = k_uAPICallInvalid;
    enum class Operation { None, Search, Create, Join } Pending = Operation::None;
    Stamp PendingSince{}, Started = Clock::now(), LastContext{}, LastStatus{}, NextSearch{}, PortSince{};
    bool Wsa = false, Callback = false, Overflow = false, PublishedReady = false, AttemptedConnect = false, StartedHosting = false, SawNonHome = false;
    int HostFamily = AF_UNSPEC;
    unsigned short DiscoveredPort = 0;
    std::string State = "waiting", Error = "none";
    HANDLE InstanceMutex = nullptr;
    bool MutexOwned = false;
    int RelayAvailability = 0, AuthAvailability = 0, ConfigAvailability = 0, AnyRelayAvailability = 0;
    int LastSteamResult = 0;
    ConnectionDiagnostics Diagnostics;
    unsigned long long Sent = 0, Received = 0, Dropped = 0, Rejected = 0;
    unsigned long long MetadataUnavailable = 0, MetadataOversized = 0, MetadataTimeouts = 0, MetadataRecovered = 0;
    const char* LastMetadata = "none";
    Stamp LastClaimRefresh{}, NextGuestMemberCheck{};
    static Transport* Active;

    static void OnConnection(SteamNetConnectionStatusChangedCallback_t* Event)
    {
        if (!Active || !Event) return;
        ++Active->Diagnostics.Callbacks;
        Active->Diagnostics.LastCallbackState = static_cast<int>(Event->m_info.m_eState);
        if (TerminalConnectionState(Event->m_info.m_eState)) ++Active->Diagnostics.Ends;
        if (Active->StartedHosting && Event->m_info.m_hListenSocket == Active->Listener
            && Event->m_eOldState == k_ESteamNetworkingConnectionState_None
            && Event->m_info.m_eState == k_ESteamNetworkingConnectionState_Connecting) ++Active->Diagnostics.Incoming;
        const auto Existing = Active->Peers.find(Event->m_hConn);
        if (Existing != Active->Peers.end())
        {
            Existing->second.QueuedEnd.Observe(Event->m_info);
            Active->Diagnostics.ObserveEnd(Existing->second.QueuedEnd);
        }
        if (Active->Events.size() >= 64) { Active->Overflow = true; return; }
        Active->Events.push_back(*Event);
    }
    std::string Data(uint64 Id, const char* Key)
    {
        const char* Value = Api.SteamAPI_ISteamMatchmaking_GetLobbyData(Api.Match, Id, Key);
        Require(Value != nullptr && strnlen_s(Value, 513) <= 512, "lobby_metadata_size");
        return Value;
    }
    void SetData(const char* Key, const std::string& Value)
    {
        Require(Api.SteamAPI_ISteamMatchmaking_SetLobbyData(Api.Match, Lobby, Key, Value.c_str()), "lobby_metadata_write");
    }
    void PublishClaim()
    {
        const std::string Player = PlayerTag(Current, Session, Current.Local);
        const std::string Mac = Claim(Current, Session, Number(Current.Steam), Current.Local);
        Api.SteamAPI_ISteamMatchmaking_SetLobbyMemberData(Api.Match, Lobby, "player", Player.c_str());
        Api.SteamAPI_ISteamMatchmaking_SetLobbyMemberData(Api.Match, Lobby, "nonce", Session.c_str());
        Api.SteamAPI_ISteamMatchmaking_SetLobbyMemberData(Api.Match, Lobby, "claim", Mac.c_str());
    }
    void PublishLobby()
    {
        ExpectedHostTag = HostTag(Current, Session, LobbyHost);
        SetData("host", ExpectedHostTag); SetData("nonce", Session);
        SetData("claim", LobbyClaim(Current, Session, ExpectedHostTag)); SetData("ready", "0");
        SetData("group", GroupHash); SetData("protocol", Protocol); PublishClaim();
    }
    std::optional<LobbyCandidate> ReadCandidate(uint64 Id)
    {
        return ValidateLobbyMetadata(Current, GroupHash, {Data(Id, "protocol"), Data(Id, "group"),
            Data(Id, "host"), Data(Id, "nonce"), Data(Id, "claim")});
    }
    bool LobbyValid(uint64 Id)
    {
        if (!Lobby || Id != Lobby) return false;
        const auto Candidate = ReadCandidate(Id);
        if (!Candidate) return false;
        const auto Owner = ValidateJoinedOwner(Current, *Candidate, {ExpectedHostTag, Session}, true,
            [&] { return Api.SteamAPI_ISteamMatchmaking_GetLobbyOwner(Api.Match, Id); });
        if (!Owner || (LobbyHost && LobbyHost != Owner)) return false;
        LobbyHost = Owner;
        return true;
    }
    MemberCheck CheckMember(uint64 SteamId)
    {
        if (!CSteamID(SteamId).IsValid() || !CSteamID(SteamId).BIndividualAccount() || SteamId == Number(Current.Steam))
            return {MemberState::Invalid, "identity", {}};
        const int Count = Api.SteamAPI_ISteamMatchmaking_GetNumLobbyMembers(Api.Match, Lobby);
        if (Count < 1 || Count > 3) return {MemberState::Invalid, "membership", {}};
        bool Found = false;
        for (int I = 0; I < Count; ++I) if (Api.SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex(Api.Match, Lobby, I) == SteamId) Found = true;
        if (!Found) return {MemberState::Invalid, "membership", {}};
        return ValidateMemberClaim(Current, Session, SteamId, [&](const char* Key) {
            return Api.SteamAPI_ISteamMatchmaking_GetLobbyMemberData(Api.Match, Lobby, SteamId, Key);
        });
    }
    void StartCall(Operation Kind, SteamAPICall_t Call)
    {
        Require(Pending == Operation::None && Call != k_uAPICallInvalid, "steam_async_start");
        Pending = Kind; PendingCall = Call; PendingSince = Clock::now();
    }
    void Search()
    {
        ++SearchCount; DiscoveryStage = "searching";
        Api.SteamAPI_ISteamMatchmaking_AddRequestLobbyListStringFilter(Api.Match, "protocol", Protocol, k_ELobbyComparisonEqual);
        Api.SteamAPI_ISteamMatchmaking_AddRequestLobbyListStringFilter(Api.Match, "group", GroupHash.c_str(), k_ELobbyComparisonEqual);
        Api.SteamAPI_ISteamMatchmaking_AddRequestLobbyListDistanceFilter(Api.Match, k_ELobbyDistanceFilterWorldwide);
        Api.SteamAPI_ISteamMatchmaking_AddRequestLobbyListResultCountFilter(Api.Match, 20);
        StartCall(Operation::Search, Api.SteamAPI_ISteamMatchmaking_RequestLobbyList(Api.Match));
    }
    void PollCall()
    {
        if (Pending == Operation::None) return;
        Require(AgeMs(PendingSince) <= 20000, "steam_async_timeout");
        if (Pending == Operation::Create)
        {
            LobbyCreated_t Result{};
            if (!Api.Result(PendingCall, Result)) return;
            Pending = Operation::None;
            LastSteamResult = static_cast<int>(Result.m_eResult);
            Require(Result.m_eResult == k_EResultOK && CSteamID(Result.m_ulSteamIDLobby).IsLobby(), "lobby_create_denied");
            Lobby = Result.m_ulSteamIDLobby;
            Require(Api.SteamAPI_ISteamMatchmaking_GetLobbyOwner(Api.Match, Lobby) == Number(Current.Steam), "lobby_owner");
            Require(Api.SteamAPI_ISteamMatchmaking_SetLobbyJoinable(Api.Match, Lobby, false), "lobby_joinable");
            Session = Nonce(); LobbyHost = Number(Current.Steam);
            PublishLobby();
            SteamNetworkingConfigValue_t Options[3];
            Options[0].SetInt32(k_ESteamNetworkingConfig_SendBufferSize, 262144);
            Options[1].SetInt32(k_ESteamNetworkingConfig_TimeoutInitial, 15000);
            Options[2].SetInt32(k_ESteamNetworkingConfig_TimeoutConnected, 15000);
            Listener = Api.SteamAPI_ISteamNetworkingSockets_CreateListenSocketP2P(Api.Sockets, VirtualPort, 3, Options);
            Require(Listener != k_HSteamListenSocket_Invalid, "steam_listener");
            Require(Api.SteamAPI_ISteamMatchmaking_SetLobbyJoinable(Api.Match, Lobby, true), "lobby_joinable");
            State = "host_ready";
            DiscoveryStage = "hosting_wait_port";
        }
        else if (Pending == Operation::Search)
        {
            LobbyMatchList_t Result{};
            if (!Api.Result(PendingCall, Result)) return;
            Pending = Operation::None;
            Require(Result.m_nLobbiesMatching <= 20, "lobby_search_bounds");
            uint64 Found = 0;
            std::optional<LobbyCandidate> Selected;
            for (uint32 I = 0; I < Result.m_nLobbiesMatching; ++I)
            {
                const auto Candidate = Api.SteamAPI_ISteamMatchmaking_GetLobbyByIndex(Api.Match, static_cast<int>(I));
                if (!Candidate) continue;
                const auto Metadata = ReadCandidate(Candidate);
                if (Metadata) { ++CandidateCount; Require(!Found, "multiple_party_hosts"); Found = Candidate; Selected = Metadata; }
            }
            if (Found)
            {
                Require(Selected.has_value(), "lobby_changed");
                Session = Selected->Session; ExpectedHostTag = Selected->Host; JoiningLobby = Found;
                DiscoveryStage = "joining";
                StartCall(Operation::Join, Api.SteamAPI_ISteamMatchmaking_JoinLobby(Api.Match, Found));
            }
            else { DiscoveryStage = "waiting_for_host"; NextSearch = Clock::now() + std::chrono::seconds(2); }
        }
        else
        {
            LobbyEnter_t Result{};
            if (!Api.Result(PendingCall, Result)) return;
            Pending = Operation::None;
            LastSteamResult = static_cast<int>(Result.m_EChatRoomEnterResponse);
            Require(Result.m_EChatRoomEnterResponse == k_EChatRoomEnterResponseSuccess && CSteamID(Result.m_ulSteamIDLobby).IsLobby(), "lobby_join_denied");
            Lobby = Result.m_ulSteamIDLobby;
            Require(Lobby == JoiningLobby && LobbyValid(Lobby), "lobby_changed");
            JoiningLobby = 0; DiscoveryStage = "joined_wait_ready";
            PublishClaim();
        }
    }
    void BeginHost(const std::set<Endpoint>& Before)
    {
        Require(!StartedHosting && Current.IsLeader() && Current.RequestHost
            && Current.Stage == "home" && Current.HostPort == 0, "host_start_context");
        BeforeListen = Before;
        StartedHosting = true;
        if (Current.IsSolo()) return;
        DiscoveryStage = "creating";
        StartCall(Operation::Create, Api.SteamAPI_ISteamMatchmaking_CreateLobby(Api.Match, k_ELobbyTypePublic, 3));
    }
    bool HostReady() const { return StartedHosting && (Current.IsSolo() || Lobby != 0); }
    void DiscoverPort(const std::set<Endpoint>& Now)
    {
        if (DiscoveredPort)
        {
            Require(!Current.HostPort || Current.HostPort == DiscoveredPort, "host_port_changed");
            Require(Now.count({HostFamily, DiscoveredPort}) == 1, "host_socket_lost");
            return;
        }
        if (PortSince == Stamp{}) PortSince = Clock::now();
        std::set<unsigned short> Ports;
        std::set<Endpoint> Added;
        for (const auto& E : Now) if (!BeforeListen.count(E)) { Ports.insert(E.second); Added.insert(E); }
        Require(Ports.size() <= 1, "host_port_ambiguous");
        if (Ports.empty()) { Require(AgeMs(PortSince) <= 15000, "host_port_missing"); return; }
        const auto Port = *Ports.begin();
        Require(Port >= 1024 && (!Current.HostPort || Current.HostPort == Port), "host_port_mismatch");
        HostFamily = Added.count({AF_INET, Port}) ? AF_INET : AF_INET6;
        DiscoveredPort = Port;
        if (!Current.IsSolo()) SetData("ready", "1");
        PublishedReady = true;
        DiscoveryStage = "hosting_ready";
    }
    void Reject(HSteamNetConnection Handle)
    {
        ++Rejected;
        // Steamv153 reserves 3xxx and above; 2xxx is application exception space.
        Api.SteamAPI_ISteamNetworkingSockets_CloseConnection(Api.Sockets, Handle, 2001, "party_admission", false);
    }
    void ProcessEvents()
    {
        Require(!Overflow, "connection_event_overflow");
        for (const auto& Event : Events)
        {
            const auto Existing = Peers.find(Event.m_hConn);
            if (Existing != Peers.end())
            {
                Existing->second.QueuedEnd.Observe(Event.m_info);
                Diagnostics.ObserveEnd(Existing->second.QueuedEnd);
                continue;
            }
            if (Event.m_info.m_eState != k_ESteamNetworkingConnectionState_Connecting) continue;
            if (!StartedHosting || Event.m_info.m_hListenSocket != Listener || Peers.size() >= Current.Members.size() - 1)
            { Reject(Event.m_hConn); continue; }
            Peer New;
            New.Connection = Event.m_hConn;
            New.SteamId = Event.m_info.m_identityRemote.GetSteamID64();
            Peers.emplace(Event.m_hConn, std::move(New));
        }
        Events.clear();
    }
    void ConnectGuest()
    {
        if (Current.IsLeader() || !Lobby || AttemptedConnect || Data(Lobby, "ready") != "1") return;
        if (Clock::now() < NextGuestMemberCheck) return;
        NextGuestMemberCheck = Clock::now() + std::chrono::milliseconds(200);
        const auto Host = CheckMember(LobbyHost);
        if (Host.State != MemberState::Valid || Host.Player != Current.Leader) return;
        Require(LobbyValid(Lobby), "lobby_changed");
        DiscoveryStage = "connecting";
        SteamNetworkingIdentity Remote{}; Remote.SetSteamID64(LobbyHost);
        SteamNetworkingConfigValue_t Options[3];
        Options[0].SetInt32(k_ESteamNetworkingConfig_SendBufferSize, 262144);
        Options[1].SetInt32(k_ESteamNetworkingConfig_TimeoutInitial, 15000);
        Options[2].SetInt32(k_ESteamNetworkingConfig_TimeoutConnected, 15000);
        Peer New; New.SteamId = LobbyHost; New.Player = Host.Player; New.Accepted = New.Outbound = true;
        New.Local.Open(AF_INET);
        ++Diagnostics.Attempts;
        New.Connection = Api.SteamAPI_ISteamNetworkingSockets_ConnectP2P(Api.Sockets, Remote, VirtualPort, 3, Options);
        Require(New.Connection != k_HSteamNetConnection_Invalid, "steam_connect");
        AttemptedConnect = true;
        const auto Handle = New.Connection;
        Peers.emplace(Handle, std::move(New));
    }
    bool Admit(Peer& P, const SteamNetConnectionInfo_t& Info)
    {
        if (Info.m_identityRemote.GetSteamID64() != P.SteamId || (Info.m_nFlags & k_nSteamNetworkConnectionInfoFlags_Unauthenticated))
        {
            LastMetadata = "identity";
            P.Admission.Observe({MemberState::Invalid, "identity", {}}, Clock::now());
            return false;
        }
        const auto Now = Clock::now();
        if (P.Admission.Due(Now))
        {
            auto Result = CheckMember(P.SteamId);
            if (Result.State != MemberState::Valid) LastMetadata = Result.Reason;
            if (Result.State == MemberState::Unavailable) ++MetadataUnavailable;
            if (strcmp(Result.Reason, "oversized") == 0) ++MetadataOversized;
            if (P.Admission.MissingSince && Result.State == MemberState::Valid) ++MetadataRecovered;
            P.Admission.Observe(std::move(Result), Now);
        }
        if (!P.Admission.CanForward()) return false;
        const auto& Player = P.Admission.Latest.Player;
        if (!P.Player.empty() && P.Player != Player) return false;
        for (const auto& Pair : Peers)
            if (Pair.first != P.Connection && Pair.second.Accepted && (Pair.second.Player == Player || Pair.second.SteamId == P.SteamId)) return false;
        P.Player = Player;
        return true;
    }
    void Forward(Peer& P)
    {
        if (AgeMs(P.BudgetStart) >= 1000) { P.BudgetStart = Clock::now(); P.PacketBudget = 0; }
        SteamNetworkingMessage_t* Messages[Batch]{};
        const int Count = Api.SteamAPI_ISteamNetworkingSockets_ReceiveMessagesOnConnection(Api.Sockets, P.Connection, Messages, Batch);
        Require(Count >= 0 && Count <= Batch, "steam_receive");
        for (int I = 0; I < Count; ++I)
        {
            auto* Message = Messages[I];
            if (!Message) { ++Dropped; continue; }
            const bool Valid = Message->m_conn == P.Connection && Message->m_identityPeer.GetSteamID64() == P.SteamId
                && Message->m_cbSize >= 0 && Message->m_cbSize <= MaxPacket && ++P.PacketBudget <= 2000;
            if (Valid && (StartedHosting || P.Local.ClientSize))
            {
                const int SentBytes = StartedHosting
                    ? send(P.Local.Socket, static_cast<const char*>(Message->m_pData), Message->m_cbSize, 0)
                    : sendto(P.Local.Socket, static_cast<const char*>(Message->m_pData), Message->m_cbSize, 0, reinterpret_cast<const sockaddr*>(&P.Local.Client), P.Local.ClientSize);
                if (SentBytes == Message->m_cbSize) ++Received; else ++Dropped;
            }
            else ++Dropped;
            Api.SteamAPI_SteamNetworkingMessage_t_Release(Message);
        }
        for (int I = 0; I < Batch; ++I)
        {
            char Packet[MaxPacket + 1]; sockaddr_storage Sender{}; int SenderSize = sizeof(Sender);
            const int Size = recvfrom(P.Local.Socket, Packet, sizeof(Packet), 0, reinterpret_cast<sockaddr*>(&Sender), &SenderSize);
            if (Size == SOCKET_ERROR)
            {
                const int Code = WSAGetLastError();
                if (Code == WSAEWOULDBLOCK) break;
                if (Code == WSAEMSGSIZE || Code == WSAECONNRESET) { ++Dropped; continue; }
                throw Failure("udp_receive");
            }
            if (Size > MaxPacket || ++P.PacketBudget > 2000) { ++Dropped; continue; }
            if (!StartedHosting)
            {
                const auto* SenderV4 = reinterpret_cast<const sockaddr_in*>(&Sender);
                if (Sender.ss_family != AF_INET || SenderV4->sin_addr.s_addr != htonl(INADDR_LOOPBACK)) { ++Dropped; continue; }
                if (!P.Local.ClientSize)
                {
                    const auto Owned = UdpEndpoints(Game.Pid);
                    const auto SourcePort = ntohs(SenderV4->sin_port);
                    if (!Owned.count({AF_INET, SourcePort}) && !Owned.count({AF_INET6, SourcePort})) { ++Dropped; continue; }
                    P.Local.Client = Sender; P.Local.ClientSize = SenderSize;
                }
                const auto* Expected = reinterpret_cast<const sockaddr_in*>(&P.Local.Client);
                if (SenderV4->sin_port != Expected->sin_port) { ++Dropped; continue; }
            }
            const auto Result = Api.SteamAPI_ISteamNetworkingSockets_SendMessageToConnection(Api.Sockets, P.Connection, Packet,
                static_cast<uint32>(Size), k_nSteamNetworkingSend_UnreliableNoDelay, nullptr);
            if (Result == k_EResultOK) ++Sent; else ++Dropped;
        }
    }
    void PollPeers()
    {
        for (auto It = Peers.begin(); It != Peers.end();)
        {
            auto& P = It->second;
            SteamNetConnectionInfo_t Info{};
            const bool Exists = Api.SteamAPI_ISteamNetworkingSockets_GetConnectionInfo(Api.Sockets, P.Connection, &Info);
            Diagnostics.Poll(Exists ? &Info : nullptr, P.QueuedEnd);
            const bool Ended = !Exists || Info.m_eState == k_ESteamNetworkingConnectionState_ClosedByPeer
                || Info.m_eState == k_ESteamNetworkingConnectionState_ProblemDetectedLocally || Info.m_eState == k_ESteamNetworkingConnectionState_None;
            if (Ended)
            {
                Api.SteamAPI_ISteamNetworkingSockets_CloseConnection(Api.Sockets, P.Connection, 0, "closed", false);
                It = Peers.erase(It);
                Require(StartedHosting, "host_connection_lost");
                continue;
            }
            // ConnectP2P allocates an outgoing handle before Steam authenticates
            // it. Accepted here only means no local AcceptConnection is needed.
            // Wait for Connected without forwarding or starting metadata grace;
            // incoming and previously authenticated peers still use strict Admit.
            if (P.Outbound && !P.Connected && (Info.m_eState == k_ESteamNetworkingConnectionState_Connecting
                || Info.m_eState == k_ESteamNetworkingConnectionState_FindingRoute))
            {
                Require(AgeMs(P.Since) <= 20000, "connection_timeout");
                ++It;
                continue;
            }
            const bool Admitted = Admit(P, Info);
            if (!Admitted && P.Admission.Latest.State == MemberState::Unavailable)
            {
                // A metadata read can race a Steam membership/cache update. Hold
                // this peer's packets; never retain a previous claim as authority.
                if (P.Accepted ? P.Admission.TimedOut(Clock::now()) : AgeMs(P.Since) > 8000)
                {
                    ++MetadataTimeouts;
                    Reject(P.Connection); It = Peers.erase(It);
                    Require(StartedHosting, "host_metadata_timeout");
                    continue;
                }
                if (LastClaimRefresh == Stamp{} || AgeMs(LastClaimRefresh) >= 1000)
                { PublishClaim(); LastClaimRefresh = Clock::now(); }
                ++It;
                continue;
            }
            if (!Admitted && P.Admission.Latest.State == MemberState::Invalid
                && (P.Accepted || strcmp(P.Admission.Latest.Reason, "oversized") == 0))
            {
                Reject(P.Connection); It = Peers.erase(It);
                Require(StartedHosting, "host_claim_invalid");
                continue;
            }
            if (!P.Accepted)
            {
                if (Admitted && PublishedReady && DiscoveredPort && Info.m_eState == k_ESteamNetworkingConnectionState_Connecting)
                {
                    P.Local.Open(HostFamily, DiscoveredPort);
                    const auto AcceptResult = Api.SteamAPI_ISteamNetworkingSockets_AcceptConnection(Api.Sockets, P.Connection);
                    Diagnostics.LastAcceptResult = static_cast<int>(AcceptResult);
                    if (AcceptResult != k_EResultOK)
                    { Reject(P.Connection); It = Peers.erase(It); continue; }
                    ++Diagnostics.Accepted;
                    P.Accepted = true;
                }
                else if (AgeMs(P.Since) > 8000)
                { Reject(P.Connection); It = Peers.erase(It); continue; }
            }
            else if (!Admitted && (P.Connected || Info.m_eState == k_ESteamNetworkingConnectionState_Connected))
            {
                Reject(P.Connection); It = Peers.erase(It);
                Require(StartedHosting, "host_claim_lost");
                continue;
            }
            if (Info.m_eState == k_ESteamNetworkingConnectionState_Connected && P.Accepted && Admitted)
            {
                if (!P.Connected) ++Diagnostics.Connected;
                P.Connected = true;
                DiscoveryStage = "connected";
                Forward(P);
            }
            else Require(AgeMs(P.Since) <= 20000, "connection_timeout");
            ++It;
        }
    }
    void CheckContext()
    {
        const auto Next = ReadContext(ContextPath);
        if (Next)
        {
            Fresh(*Next);
            Require(SameParty(Initial, *Next), "party_context_changed");
            Require(Next->Revision == Initial.Revision, "context_revision_changed");
            if (Next->Stage == "stopped") { Current = *Next; return; }
            Require(!SawNonHome || Next->Stage != "home", "game_returned_home");
            if (StartedHosting) Require(Next->RequestHost, "host_request_cancelled");
            Current = *Next;
        }
        Fresh(Current);
        if (Current.Stage != "home" && Current.Stage != "stopped") SawNonHome = true;
        Require(Game.Alive(), "game_process_exited");
        if (!Current.IsSolo()) Api.Check(Current);
        if (Lobby)
        {
            Require(LobbyValid(Lobby), "lobby_context_changed");
            const int Count = Api.SteamAPI_ISteamMatchmaking_GetNumLobbyMembers(Api.Match, Lobby);
            bool LocalPresent = false;
            Require(Count >= 1 && Count <= 3, "lobby_membership_lost");
            for (int I = 0; I < Count; ++I) if (Api.SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex(Api.Match, Lobby, I) == Number(Current.Steam)) LocalPresent = true;
            Require(LocalPresent, "lobby_membership_lost");
        }
        if (HostReady() && Current.Stage != "home") DiscoverPort(UdpEndpoints(Game.Pid));
    }
    std::string StatusText()
    {
        unsigned Connected = 0; unsigned short LocalPort = StartedHosting ? DiscoveredPort : 0;
        for (const auto& Pair : Peers) if (Pair.second.Connected) { ++Connected; if (!StartedHosting) LocalPort = Pair.second.Local.Port; }
        if (State == "failed" || State == "stopped") LocalPort = 0;
        if (State != "failed" && State != "stopped")
        {
            if (HostReady())
            {
                State = Connected ? "connected" : "host_ready";
                DiscoveryStage = Connected ? "connected" : (PublishedReady ? "hosting_ready" : "hosting_wait_port");
            }
            else if (Connected) State = Current.Stage == "active" ? "connected" : "join_ready";
            else State = "waiting";
        }
        std::ostringstream Out;
        Out << "version=1\nrevision=" << Current.Revision << "\nheartbeat=" << UnixNow() << "\nstate=" << State
            << "\nlocal_port=" << LocalPort << "\npeer_count=" << Connected << "\nerror=" << Error
            << "\nsession=" << (Session.empty() ? "0" : Session)
            << "\npackets_sent=" << Sent << "\npackets_received=" << Received << "\npackets_dropped=" << Dropped
            << "\nconnections_rejected=" << Rejected << "\ngame_pid=" << Game.Pid << "\n";
        Out << "relay=" << RelayAvailability << "\nauth=" << AuthAvailability << "\nrelay_config=" << ConfigAvailability
            << "\nany_relay=" << AnyRelayAvailability << "\nlast_steam_result=" << LastSteamResult
            << "\nlast_connection_end_reason=" << Diagnostics.LastEndReason
            << "\nconnection_attempt_count=" << Diagnostics.Attempts << "\nincoming_connection_count=" << Diagnostics.Incoming
            << "\naccept_count=" << Diagnostics.Accepted << "\nconnected_count=" << Diagnostics.Connected
            << "\ncallback_count=" << Diagnostics.Callbacks << "\nconnection_end_count=" << Diagnostics.Ends
            << "\nlast_callback_state=" << Diagnostics.LastCallbackState << "\nlast_connection_state=" << Diagnostics.LastState
            << "\nlast_connection_info_valid=" << Diagnostics.LastInfoValid << "\nlast_accept_result=" << Diagnostics.LastAcceptResult
            << "\nlast_connection_flags=" << Diagnostics.LastFlags << "\nend_debug_kind=" << Diagnostics.EndKind
            << "\nnetwork_identity_available=" << Diagnostics.IdentityAvailable << "\nnetwork_identity_matches_user=" << Diagnostics.IdentityMatchesUser
            << "\nmember_metadata_unavailable=" << MetadataUnavailable << "\nmember_metadata_oversized=" << MetadataOversized
            << "\nmember_metadata_timeouts=" << MetadataTimeouts << "\nmember_metadata_recovered=" << MetadataRecovered
            << "\nlast_member_metadata=" << LastMetadata
            << "\ndiscovery_stage=" << DiscoveryStage << "\nsearch_count=" << SearchCount << "\ncandidate_count=" << CandidateCount
            << "\nstatus_write_retries=" << Status.Retries << "\nstatus_last_write_error=" << Status.LastError << "\n";
        return Out.str();
    }
    bool WriteStatus()
    {
        // One attempt per poll; a locked reader must not stall Steam callbacks
        // or packet forwarding. Only a successful replace publishes this record.
        LastStatus = Clock::now();
        return Status.Publish(StatusPath, StatusText());
    }
    void Cleanup()
    {
        Active = nullptr;
        if (Callback) Api.SteamAPI_ISteamNetworkingUtils_SetGlobalCallback_SteamNetConnectionStatusChanged(Api.Network, nullptr);
        for (auto& Pair : Peers) Api.SteamAPI_ISteamNetworkingSockets_CloseConnection(Api.Sockets, Pair.first, 0, "stopped", false);
        Peers.clear();
        if (Listener != k_HSteamListenSocket_Invalid) Api.SteamAPI_ISteamNetworkingSockets_CloseListenSocket(Api.Sockets, Listener);
        if (Lobby)
        {
            if (StartedHosting && Api.SteamAPI_ISteamMatchmaking_GetLobbyOwner(Api.Match, Lobby) == Number(Current.Steam))
            {
                Api.SteamAPI_ISteamMatchmaking_SetLobbyData(Api.Match, Lobby, "ready", "0");
                Api.SteamAPI_ISteamMatchmaking_SetLobbyJoinable(Api.Match, Lobby, false);
            }
            Api.SteamAPI_ISteamMatchmaking_LeaveLobby(Api.Match, Lobby);
        }
        Api.Close();
        if (Wsa) { WSACleanup(); Wsa = false; }
    }
public:
    int Run(const std::filesystem::path& Dll, const std::filesystem::path& GameExe,
        const std::filesystem::path& ContextFile, const std::filesystem::path& StatusFile, unsigned long long ExpectedRevision)
    {
        ContextPath = ContextFile; StatusPath = StatusFile;
        try
        {
            Require(ContextPath.is_absolute() && StatusPath.is_absolute() && ContextPath != StatusPath, "ipc_paths");
            Require(ExpectedRevision > 0, "expected_revision");
            Current.Revision = ExpectedRevision;
            Game.Find(GameExe);
            auto MutexPath = ContextPath.lexically_normal().make_preferred().wstring();
            std::transform(MutexPath.begin(), MutexPath.end(), MutexPath.begin(), [](wchar_t C) { return static_cast<wchar_t>(std::towlower(C)); });
            const auto PathHash = Digest(std::string(reinterpret_cast<const char*>(MutexPath.data()), MutexPath.size() * sizeof(wchar_t)));
            const auto MutexName = L"Local\\OSPlusPartyPracticeTransport_" + std::to_wstring(Game.Pid) + L"_" + std::wstring(PathHash.begin(), PathHash.end());
            InstanceMutex = CreateMutexW(nullptr, FALSE, MutexName.c_str());
            Require(InstanceMutex != nullptr, "instance_mutex");
            const DWORD Acquired = WaitForSingleObject(InstanceMutex, 3000);
            Require(Acquired == WAIT_OBJECT_0 || Acquired == WAIT_ABANDONED, "instance_busy");
            MutexOwned = true;
            const auto InitialWait = Clock::now();
            while (true)
            {
                const auto First = ReadContext(ContextPath);
                if (First && First->Revision == ExpectedRevision && First->Stage == "home"
                    && UnixNow() - First->Heartbeat >= -2 && UnixNow() - First->Heartbeat <= 5)
                { Current = Initial = *First; break; }
                Require(Game.Alive(), "game_process_exited");
                Require(AgeMs(InitialWait) <= 5000, "initial_context_timeout");
                std::this_thread::sleep_for(std::chrono::milliseconds(50));
            }
            WSADATA Data{}; Require(WSAStartup(MAKEWORD(2, 2), &Data) == 0, "winsock_init"); Wsa = true;
            // SameParty pins the roster to this revision. A party change must
            // restart the helper, never turn a solo session into a public lobby.
            const bool Solo = Current.IsSolo();
            if (!Solo)
            {
                GroupHash = Digest(Current.Group);
                Api.Load(Dll); Api.Check(Current);
                Active = this;
                Callback = Api.SteamAPI_ISteamNetworkingUtils_SetGlobalCallback_SteamNetConnectionStatusChanged(Api.Network, OnConnection);
                Require(Callback, "steam_callback");
                Api.SteamAPI_ISteamNetworkingUtils_InitRelayNetworkAccess(Api.Network);
                Api.SteamAPI_ISteamNetworkingSockets_InitAuthentication(Api.Sockets);
            }
            WriteStatus();
            bool NetworkReady = false;
            while (true)
            {
                if (!Solo)
                {
                    Api.SteamAPI_RunCallbacks();
                    // The global config callback uses the Sockets dispatcher.
                    Api.SteamAPI_ISteamNetworkingSockets_RunCallbacks(Api.Sockets);
                }
                if (LastContext == Stamp{} || AgeMs(LastContext) >= 200)
                {
                    CheckContext(); LastContext = Clock::now();
                    if (Current.Stage == "stopped") { State = "stopped"; break; }
                }
                if (Solo)
                {
                    if (Current.RequestHost && !StartedHosting) BeginHost(UdpEndpoints(Game.Pid));
                }
                else if (!NetworkReady)
                {
                    SteamRelayNetworkStatus_t Relay{}; SteamNetAuthenticationStatus_t Auth{};
                    const auto RelayResult = Api.SteamAPI_ISteamNetworkingUtils_GetRelayNetworkStatus(Api.Network, &Relay);
                    const auto AuthResult = Api.SteamAPI_ISteamNetworkingSockets_GetAuthenticationStatus(Api.Sockets, &Auth);
                    RelayAvailability = static_cast<int>(RelayResult); AuthAvailability = static_cast<int>(AuthResult);
                    ConfigAvailability = static_cast<int>(Relay.m_eAvailNetworkConfig); AnyRelayAvailability = static_cast<int>(Relay.m_eAvailAnyRelay);
                    NetworkReady = RelayResult == k_ESteamNetworkingAvailability_Current && Relay.m_eAvailAnyRelay == k_ESteamNetworkingAvailability_Current
                        && Relay.m_eAvailNetworkConfig == k_ESteamNetworkingAvailability_Current && AuthResult == k_ESteamNetworkingAvailability_Current;
                    Require(NetworkReady || AgeMs(Started) <= 30000, "steam_readiness_timeout");
                    if (NetworkReady)
                    {
                        // Steamv153 steam_api_flat.h:1039; read-only and never an admission gate.
                        SteamNetworkingIdentity Identity{};
                        const bool Available = Api.SteamAPI_ISteamNetworkingSockets_GetIdentity(Api.Sockets, &Identity);
                        Diagnostics.Identity(Available, Identity, Api.SteamAPI_ISteamUser_GetSteamID(Api.User));
                    }
                }
                else
                {
                    if (Current.IsLeader() && Current.RequestHost && !StartedHosting)
                        BeginHost(UdpEndpoints(Game.Pid));
                    if (!Current.IsLeader() && !Lobby && Pending == Operation::None && Clock::now() >= NextSearch) Search();
                    PollCall(); ConnectGuest(); ProcessEvents(); PollPeers();
                }
                if (AgeMs(LastStatus) >= 200) WriteStatus();
                std::this_thread::sleep_for(std::chrono::milliseconds(Solo ? 50 : 5));
            }
        }
        catch (const Failure& Problem) { State = "failed"; Error = Problem.what(); }
        catch (...) { State = "failed"; Error = "unexpected_exception"; }
        Cleanup();
        // A duplicate process must never overwrite the active owner's status.
        if (MutexOwned)
        {
            // Networking is already closed. A final retry always constructs the
            // terminal state afresh, never replays an earlier ready snapshot.
            DiscoveryStage = State;
            const bool Published = PublishFinalStatus(Status, [&] { return WriteStatus(); });
            if (!Published) std::printf("[OSPLUS_PARTY_TRANSPORT] status_write_failed=1\n");
        }
        std::printf("[OSPLUS_PARTY_TRANSPORT] state=%s error=%s packets_sent=%llu packets_received=%llu\n", State.c_str(), Error.c_str(), Sent, Received);
        return State == "stopped" ? 0 : 1;
    }
    ~Transport()
    {
        if (MutexOwned) ReleaseMutex(InstanceMutex);
        if (InstanceMutex) CloseHandle(InstanceMutex);
    }
};
Transport* Transport::Active = nullptr;

unsigned TestSoloHost(const Context& C)
{
    unsigned Controls = 0;
    Transport T;
    T.Current = C;
    Require(C.IsSolo() && !T.HostReady() && T.StatusText().find("\nstate=waiting\n") != std::string::npos,
        "test_solo_wait_for_request"); ++Controls;
    // The Steam functions are deliberately unset. No real OS endpoints.
    constexpr unsigned short ExistingPort = 6000, NewPort = 7777;
    T.BeginHost({{AF_INET,ExistingPort}});
    const auto Pending = T.StatusText();
    Require(T.HostReady() && Pending.find("\nstate=host_ready\nlocal_port=0\npeer_count=0\n") != std::string::npos
        && Pending.find("\ndiscovery_stage=hosting_wait_port\n") != std::string::npos, "test_solo_pre_travel"); ++Controls;
    T.Current.Stage = "listening";
    T.DiscoverPort({{AF_INET,ExistingPort}});
    Require(!T.PublishedReady, "test_solo_wait_for_listener"); ++Controls;
    T.DiscoverPort({{AF_INET,ExistingPort},{AF_INET,NewPort}});
    const auto Ready = T.StatusText();
    Require(Ready.find("\nstate=host_ready\nlocal_port=7777\npeer_count=0\n") != std::string::npos
        && Ready.find("\ndiscovery_stage=hosting_ready\n") != std::string::npos, "test_solo_ready"); ++Controls;
    T.Current.HostPort = NewPort;
    T.Current.Stage = "active";
    T.DiscoverPort({{AF_INET,NewPort}});
    Require(T.Session.empty() && T.SearchCount == 0 && T.Lobby == 0 && T.Pending == Transport::Operation::None
        && T.Listener == k_HSteamListenSocket_Invalid && T.Peers.empty(), "test_solo_no_steam"); ++Controls;
    auto Changed = C; Changed.Members.insert("fixture_b");
    Require(!Changed.IsSolo() && !SameParty(Changed, C), "test_solo_party_change"); ++Controls;
    bool Lost = false;
    try { T.DiscoverPort({}); } catch (const Failure& Problem) { Lost = std::string(Problem.what()) == "host_socket_lost"; }
    Require(Lost, "test_solo_listener_lost"); ++Controls;
    T.State = "stopped";
    Require(T.StatusText().find("\nstate=stopped\nlocal_port=0\n") != std::string::npos, "test_solo_stopped"); ++Controls;
    T.Cleanup();
    return Controls;
}

unsigned TestMemberAdmission(const Context& C)
{
    unsigned Controls = 0;
    const std::string Session(32, 'd');
    const uint64 Remote = CSteamID(2, k_EUniversePublic, k_EAccountTypeIndividual).ConvertToUint64();
    const std::array<std::string, 3> Good{PlayerTag(C, Session, "fixture_b"), Session, Claim(C, Session, Remote, "fixture_b")};
    auto ReadFixture = [&](const auto& Values, int Missing = -1) {
        return ValidateMemberClaim(C, Session, Remote, [&](const char* Key) -> const char* {
            const int Index = strcmp(Key, "player") == 0 ? 0 : (strcmp(Key, "nonce") == 0 ? 1 : 2);
            return Index == Missing ? nullptr : Values[Index].c_str();
        });
    };
    Require(ReadFixture(Good).State == MemberState::Valid, "test_member_valid"); ++Controls;
    auto Raw = Good; Raw[0] = "fixture_b";
    Require(ReadFixture(Raw).State == MemberState::Invalid, "test_member_no_raw_id"); ++Controls;
    Require(Good[0] != PlayerTag(C, std::string(32, 'c'), "fixture_b")
        && Good[0] != PlayerTag(C, Session, "fixture_a"), "test_member_tag_scope"); ++Controls;
    for (int I = 0; I < 3; ++I)
    {
        const auto Missing = ReadFixture(Good, I);
        Require(Missing.State == MemberState::Unavailable && strcmp(Missing.Reason, "null") == 0, "test_member_null"); ++Controls;
        auto Empty = Good; Empty[I].clear();
        Require(ReadFixture(Empty).State == MemberState::Unavailable, "test_member_empty"); ++Controls;
        auto Oversized = Good; Oversized[I] = std::string(513, 'x');
        const auto Bad = ReadFixture(Oversized);
        Require(Bad.State == MemberState::Invalid && strcmp(Bad.Reason, "oversized") == 0, "test_member_oversized"); ++Controls;
    }
    for (int I = 0; I < 3; ++I)
    {
        auto Changed = Good; Changed[I] = I == 0 ? "outsider" : std::string(I == 1 ? 32 : 64, '0');
        Require(ReadFixture(Changed).State == MemberState::Invalid, "test_member_changed_claim"); ++Controls;
    }
    std::array<char, 513> Unterminated{}; Unterminated.fill('x');
    Require(ValidateMemberClaim(C, Session, Remote, [&](const char*) { return Unterminated.data(); }).State == MemberState::Invalid,
        "test_member_bounded_read"); ++Controls;
    MemberAdmission Gate;
    const auto Start = Clock::now();
    Gate.Observe({MemberState::Unavailable, "null", {}}, Start);
    Require(!Gate.CanForward() && !Gate.Due(Start + std::chrono::milliseconds(199))
        && Gate.Due(Start + std::chrono::milliseconds(200)), "test_member_retry_rate"); ++Controls;
    Gate.Observe({MemberState::Unavailable, "empty", {}}, Start + std::chrono::seconds(4));
    Require(!Gate.TimedOut(Start + std::chrono::milliseconds(4999)) && Gate.TimedOut(Start + std::chrono::seconds(5)),
        "test_member_retry_does_not_extend_deadline"); ++Controls;
    Gate.Observe({MemberState::Valid, "valid", "fixture_b"}, Start + std::chrono::seconds(5));
    Require(Gate.CanForward() && !Gate.MissingSince, "test_member_retry_recovers"); ++Controls;

    // Invoke the actual peer poll with offline SDK fakes. Forwarding functions
    // intentionally stay null: unavailable/invalid admission must never reach them.
    static std::array<std::string, 3> Values;
    static int MissingKey, ConnectionFlags;
    static ESteamNetworkingConnectionState ConnectionState;
    static unsigned Reads, Closed, RefreshWrites, ForwardCalls;
    static uint64 RemoteId, LocalId, ConnectionIdentity;
    auto Seed = [&](Transport& T) {
        Values = Good; MissingKey = -1; ConnectionFlags = 0; Reads = Closed = RefreshWrites = ForwardCalls = 0;
        ConnectionState = k_ESteamNetworkingConnectionState_Connected;
        RemoteId = ConnectionIdentity = Remote; LocalId = Number(C.Steam);
        T.Current = C; T.Session = Session; T.Lobby = 1; T.StartedHosting = true;
        T.Api.SteamAPI_ISteamMatchmaking_GetNumLobbyMembers = [](ISteamMatchmaking*, uint64) { return 2; };
        T.Api.SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex = [](ISteamMatchmaking*, uint64, int I) { return I == 0 ? LocalId : RemoteId; };
        T.Api.SteamAPI_ISteamMatchmaking_GetLobbyMemberData = [](ISteamMatchmaking*, uint64, uint64, const char* Key) -> const char* {
            ++Reads;
            const int Index = strcmp(Key, "player") == 0 ? 0 : (strcmp(Key, "nonce") == 0 ? 1 : 2);
            return Index == MissingKey ? nullptr : Values[Index].c_str();
        };
        T.Api.SteamAPI_ISteamMatchmaking_SetLobbyMemberData = [](ISteamMatchmaking*, uint64, const char*, const char*) { ++RefreshWrites; };
        T.Api.SteamAPI_ISteamNetworkingSockets_GetConnectionInfo = [](ISteamNetworkingSockets*, HSteamNetConnection, SteamNetConnectionInfo_t* Info) {
            Info->m_eState = ConnectionState; Info->m_nFlags = ConnectionFlags;
            Info->m_identityRemote.SetSteamID64(ConnectionIdentity); return true;
        };
        T.Api.SteamAPI_ISteamNetworkingSockets_CloseConnection = [](ISteamNetworkingSockets*, HSteamNetConnection, int, const char*, bool) {
            ++Closed; return true;
        };
        Peer P; P.Connection = 17; P.SteamId = Remote; P.Accepted = P.Connected = true;
        T.Peers.emplace(17, std::move(P));
    };
    {
        Transport T; Seed(T);
        auto& P = T.Peers.at(17);
        SteamNetConnectionInfo_t Info{}; Info.m_identityRemote.SetSteamID64(Remote);
        Require(T.Admit(P, Info) && P.Player == "fixture_b", "test_peer_initial_claim"); ++Controls;
        MissingKey = 1; P.Admission.NextCheck = {};
        T.PollPeers();
        Require(T.Peers.size() == 1 && !P.Admission.CanForward() && Closed == 0 && RefreshWrites == 3
            && T.MetadataUnavailable == 1, "test_peer_null_holds_without_host_failure"); ++Controls;
        const auto PreviousReads = Reads;
        T.PollPeers();
        Require(Reads == PreviousReads && RefreshWrites == 3, "test_peer_poll_and_refresh_bounded"); ++Controls;
        MissingKey = -1; P.Admission.NextCheck = {};
        Require(T.Admit(P, Info) && T.MetadataRecovered == 1 && Closed == 0, "test_peer_map_gap_recovery"); ++Controls;
        // Steam identity checks bypass the 200 ms metadata cache.
        Info.m_nFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated;
        Require(!T.Admit(P, Info) && P.Admission.Latest.State == MemberState::Invalid, "test_peer_identity_not_cached"); ++Controls;
    }
    {
        Transport T; Seed(T); MissingKey = 0;
        T.PollPeers(); T.Peers.at(17).Admission.MissingSince = Clock::now() - std::chrono::seconds(5);
        T.PollPeers();
        Require(T.Peers.empty() && Closed == 1 && T.MetadataTimeouts == 1, "test_peer_missing_timeout_only_peer"); ++Controls;
    }
    {
        Transport T; Seed(T); Values[2] = std::string(513, 'x');
        Peer Other; Other.Connection = 18; Other.SteamId = Remote; Other.Accepted = true;
        Other.Admission.Observe({MemberState::Unavailable, "null", {}}, Clock::now());
        T.Peers.emplace(18, std::move(Other));
        T.PollPeers();
        Require(T.Peers.size() == 1 && T.Peers.count(18) == 1 && Closed == 1 && T.MetadataOversized == 1,
            "test_peer_oversized_does_not_end_host_or_other_peer"); ++Controls;
    }
    {
        Transport T; Seed(T); T.StartedHosting = false; MissingKey = 2;
        T.PollPeers(); T.Peers.at(17).Admission.MissingSince = Clock::now() - std::chrono::seconds(5);
        bool Timeout = false;
        try { T.PollPeers(); } catch (const Failure& Problem) { Timeout = std::string(Problem.what()) == "host_metadata_timeout"; }
        Require(Timeout && Closed == 1 && T.Peers.empty(), "test_guest_missing_host_bounded"); ++Controls;
    }
    {
        Transport T; Seed(T); ConnectionFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated;
        auto& P = T.Peers.at(17); P.Accepted = P.Connected = false;
        T.PollPeers();
        Require(T.Peers.size() == 1 && Closed == 0 && !P.Admission.CanForward(), "test_initial_authentication_keeps_admission_window"); ++Controls;
        P.Since = Clock::now() - std::chrono::seconds(9);
        T.PollPeers();
        Require(T.Peers.empty() && Closed == 1, "test_initial_authentication_deadline_preserved"); ++Controls;
    }
    {
        Transport T; Seed(T); T.StartedHosting = false;
        auto& P = T.Peers.at(17); P.Outbound = true; P.Connected = false;
        P.Since = Clock::now() - std::chrono::seconds(6);
        ConnectionState = k_ESteamNetworkingConnectionState_Connecting;
        ConnectionFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated | k_nSteamNetworkConnectionInfoFlags_Unencrypted;
        ConnectionIdentity = 0;
        T.PollPeers(); T.PollPeers();
        Require(T.Peers.size() == 1 && !P.Connected && Closed == 0 && Reads == 0 && RefreshWrites == 0
            && T.MetadataUnavailable == 0 && !P.Admission.MissingSince, "test_outbound_connecting_not_metadata_failure"); ++Controls;
        ConnectionState = k_ESteamNetworkingConnectionState_FindingRoute;
        T.PollPeers();
        Require(T.Peers.size() == 1 && !P.Connected && Closed == 0 && Reads == 0,
            "test_outbound_route_wait_does_not_forward"); ++Controls;
        ConnectionState = k_ESteamNetworkingConnectionState_Connected; ConnectionFlags = 0; ConnectionIdentity = Remote;
        T.Api.SteamAPI_ISteamNetworkingSockets_ReceiveMessagesOnConnection = [](ISteamNetworkingSockets*, HSteamNetConnection,
            SteamNetworkingMessage_t**, int) -> int { ++ForwardCalls; throw Failure("fixture_forward_reached"); };
        bool Forwarded = false;
        try { T.PollPeers(); } catch (const Failure& Problem) { Forwarded = std::string(Problem.what()) == "fixture_forward_reached"; }
        Require(Forwarded && ForwardCalls == 1 && P.Connected && P.Admission.CanForward() && Reads == 3
            && T.Diagnostics.Connected == 1 && Closed == 0, "test_outbound_authenticated_connected_may_forward"); ++Controls;
    }
    for (int Invalid = 0; Invalid < 3; ++Invalid)
    {
        Transport T; Seed(T); T.StartedHosting = false;
        auto& P = T.Peers.at(17); P.Outbound = true; P.Connected = false;
        if (Invalid == 0) ConnectionFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated;
        else ConnectionIdentity = Invalid == 1 ? 0 : LocalId;
        bool Rejected = false;
        try { T.PollPeers(); } catch (const Failure& Problem) { Rejected = std::string(Problem.what()) == "host_claim_invalid"; }
        Require(Rejected && T.Peers.empty() && Closed == 1 && Reads == 0 && ForwardCalls == 0,
            "test_outbound_connected_requires_authenticated_expected_identity"); ++Controls;
    }
    {
        Transport T; Seed(T); T.StartedHosting = false;
        auto& P = T.Peers.at(17); P.Outbound = true; P.Connected = false;
        ConnectionState = k_ESteamNetworkingConnectionState_Connecting;
        P.Since = Clock::now() - std::chrono::seconds(21);
        bool TimedOut = false;
        try { T.PollPeers(); } catch (const Failure& Problem) { TimedOut = std::string(Problem.what()) == "connection_timeout"; }
        Require(TimedOut && Reads == 0 && ForwardCalls == 0 && T.MetadataTimeouts == 0,
            "test_outbound_connection_deadline_preserved"); ++Controls;
    }
    {
        Transport T; Seed(T); T.StartedHosting = false;
        T.Peers.at(17).Outbound = true;
        ConnectionState = k_ESteamNetworkingConnectionState_Connecting;
        ConnectionFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated;
        bool Rejected = false;
        try { T.PollPeers(); } catch (const Failure& Problem) { Rejected = std::string(Problem.what()) == "host_claim_invalid"; }
        Require(Rejected && T.Peers.empty() && Closed == 1, "test_authenticated_peer_cannot_reenter_initial_grace"); ++Controls;
    }
    {
        Transport T; Seed(T);
        auto& P = T.Peers.at(17); P.Connected = false;
        ConnectionState = k_ESteamNetworkingConnectionState_Connecting;
        ConnectionFlags = k_nSteamNetworkConnectionInfoFlags_Unauthenticated;
        T.PollPeers();
        Require(T.Peers.empty() && Closed == 1 && Reads == 0, "test_accepted_inbound_does_not_get_outbound_grace"); ++Controls;
    }
    return Controls;
}

unsigned TestStatusWriter()
{
    const auto Directory = std::filesystem::temp_directory_path() / (L"OSPlusStatusWriter_" + std::to_wstring(GetCurrentProcessId())
        + L"_" + std::to_wstring(GetTickCount64()));
    Require(std::filesystem::create_directory(Directory), "test_status_directory");
    const auto Target = Directory / L"status.txt";
    const auto Temporary = Target.wstring() + L".tmp." + std::to_wstring(GetCurrentProcessId());
    struct TestFiles
    {
        std::filesystem::path Directory, Target, Temporary;
        ~TestFiles() { DeleteFileW(Temporary.c_str()); DeleteFileW(Target.c_str()); RemoveDirectoryW(Directory.c_str()); }
    } Files{Directory, Target, Temporary};
    struct LockedReader
    {
        HANDLE Handle = INVALID_HANDLE_VALUE;
        explicit LockedReader(const std::filesystem::path& Path)
        {
            Handle = CreateFileW(Path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
            Require(Handle != INVALID_HANDLE_VALUE, "test_status_reader");
        }
        void Release() { if (Handle != INVALID_HANDLE_VALUE) { CloseHandle(Handle); Handle = INVALID_HANDLE_VALUE; } }
        ~LockedReader() { Release(); }
    };
    unsigned Controls = 0;
    const std::string Original = "version=1\nrevision=7\nheartbeat=1\nstate=waiting\nlocal_port=0\npeer_count=0\n";
    const std::string Ready = "version=1\nrevision=7\nheartbeat=2\nstate=host_ready\nlocal_port=7777\npeer_count=0\n";
    const std::string Terminal = "version=1\nrevision=7\nheartbeat=3\nstate=failed\nlocal_port=0\npeer_count=0\nerror=status_publish_timeout\n";
    StatusPublisher Publisher;
    Require(Publisher.Publish(Target, Original) && ReadFile(Target, 8192) == Original, "test_status_initial"); ++Controls;
    {
        LockedReader Reader(Target);
        const auto Since = Clock::now();
        unsigned Progress = 0;
        for (unsigned I = 0; I < 12; ++I)
        {
            Require(!Publisher.Publish(Target, Ready), "test_status_locked_reader");
            ++Progress; // Other loop work can run between the single attempts.
        }
        Require(Progress == 12 && Publisher.Retries == 12 && Publisher.LastError != ERROR_SUCCESS
            && ReadFile(Target, 8192) == Original && !std::filesystem::exists(Temporary), "test_status_old_record_atomic"); ++Controls;
        std::printf("[OSPLUS_PARTY_TRANSPORT] locked_writer_attempts=12 loop_progress=12 elapsed_ms=%lld last_win32_error=%lu\n", AgeMs(Since), Publisher.LastError);
        Reader.Release();
        Require(Publisher.Publish(Target, Ready) && ReadFile(Target, 8192) == Ready && !std::filesystem::exists(Temporary), "test_status_recovery"); ++Controls;
    }
    {
        LockedReader Reader(Target);
        StatusPublisher Persistent;
        const auto Since = Clock::now();
        Require(!Persistent.Publish(Target, Original, Since)
            && !Persistent.Publish(Target, Original, Since + std::chrono::milliseconds(StatusConflictLimitMs - 1)), "test_status_conflict_window");
        bool TimedOut = false;
        try { Persistent.Publish(Target, Original, Since + std::chrono::milliseconds(StatusConflictLimitMs)); }
        catch (const Failure& Problem) { TimedOut = std::string(Problem.what()) == "status_publish_timeout"; }
        Require(TimedOut && ReadFile(Target, 8192) == Ready && !std::filesystem::exists(Temporary), "test_status_conflict_timeout"); ++Controls;
        unsigned Attempts = 0;
        // The production call occurs after Cleanup. This offline control tests
        // the exact final-writer retry path and terminal record, not Steam cleanup.
        Require(PublishFinalStatus(Persistent, [&] {
            if (++Attempts == 3) Reader.Release();
            const bool Published = Persistent.Publish(Target, Terminal);
            if (!Published) Require(ReadFile(Target, 8192) == Ready, "test_status_no_false_terminal_ack");
            return Published;
        }) && Attempts == 3 && ReadFile(Target, 8192) == Terminal, "test_status_final_after_release"); ++Controls;
    }
    {
        LockedReader Reader(Target);
        const auto Since = Clock::now();
        Require(!PublishFinalStatus(Publisher, [&] { return Publisher.Publish(Target, Original); })
            && AgeMs(Since) >= 1900 && ReadFile(Target, 8192) == Terminal, "test_status_final_bounded"); ++Controls;
        std::printf("[OSPLUS_PARTY_TRANSPORT] final_locked_writer_elapsed_ms=%lld terminal_preserved=1\n", AgeMs(Since));
    }
    bool ImmediateFailure = false;
    try { Publisher.Publish(Directory / L"missing" / L"status.txt", Original); }
    catch (const Failure& Problem) { ImmediateFailure = std::string(Problem.what()) == "status_open"; }
    Require(ImmediateFailure && !std::filesystem::exists(Temporary), "test_status_nonsharing_error"); ++Controls;
    Require(DeleteFileW(Target.c_str()) && RemoveDirectoryW(Directory.c_str()), "test_status_handles_released"); ++Controls;
    return Controls;
}
unsigned TestLobbyCandidates(const Context& C)
{
    unsigned Controls = 0;
    const auto GroupHash = Digest(C.Group);
    const auto Session = std::string(32, 'b');
    const uint64 Host = Number(C.Steam);
    const auto HostId = HostTag(C, Session, Host);
    const LobbyMetadata Good{Protocol, GroupHash, HostId, Session, LobbyClaim(C, Session, HostId)};
    const auto Candidate = ValidateLobbyMetadata(C, GroupHash, Good);
    Require(Candidate && Candidate->Host == HostId && Candidate->Session == Session, "test_lobby_metadata"); ++Controls;
    for (unsigned I = 0; I < 3; ++I)
    {
        auto Bad = Good;
        if (I == 0) Bad.ProtocolName = "unrelated";
        else if (I == 1) Bad.Group = std::string(64, 'a');
        else Bad.Host = std::string(64, 'f');
        Require(!ValidateLobbyMetadata(C, GroupHash, Bad), "test_lobby_context");
    }
    ++Controls;
    auto Excluded = C; Excluded.ExcludeSession = Session;
    Require(!ValidateLobbyMetadata(Excluded, GroupHash, Good), "test_lobby_excluded"); ++Controls;
    for (const auto& Invalid : {C.Steam, std::string(64, 'g'), std::string(63, '9'), std::string("0")})
    {
        auto Bad = Good; Bad.Host = Invalid;
        Require(!ValidateLobbyMetadata(C, GroupHash, Bad), "test_lobby_host_canonical");
    }
    ++Controls;
    auto BadMac = Good; BadMac.Mac = std::string(64, '0');
    Require(!ValidateLobbyMetadata(C, GroupHash, BadMac), "test_lobby_claim"); ++Controls;
    unsigned OwnerReads = 0;
    auto ReadOwner = [&]() -> uint64 { ++OwnerReads; return Host; };
    Require(!ValidateJoinedOwner(C, *Candidate, *Candidate, false, ReadOwner) && OwnerReads == 0, "test_lobby_owner_requires_membership"); ++Controls;
    Require(ValidateJoinedOwner(C, *Candidate, *Candidate, true, ReadOwner) == Host && OwnerReads == 1, "test_lobby_joined_owner"); ++Controls;
    Require(!ValidateJoinedOwner(C, *Candidate, *Candidate, true, [&]() -> uint64 { return Host + 1; }), "test_lobby_owner_mismatch"); ++Controls;
    auto Changed = *Candidate; Changed.Session = std::string(32, 'c');
    Require(!ValidateJoinedOwner(C, Changed, *Candidate, true, ReadOwner) && OwnerReads == 1, "test_lobby_changed_after_join"); ++Controls;
    auto DifferentLeader = C; DifferentLeader.Leader = "fixture_b";
    Require(!ValidateLobbyMetadata(DifferentLeader, GroupHash, Good), "test_lobby_leader_mismatch"); ++Controls;
    Require(HostTag(C, Changed.Session, Host) != HostId, "test_lobby_tag_scope"); ++Controls;

    // Exercise the real publish -> search -> join paths with in-memory SDK fakes.
    static std::map<std::string, std::string> LobbyData, MemberData;
    static uint64 Owner;
    Owner = Host;
    LobbyData.clear(); MemberData.clear();
    Transport Publisher;
    Publisher.Current = C; Publisher.Lobby = 1; Publisher.LobbyHost = Host;
    Publisher.Session = Session; Publisher.GroupHash = GroupHash;
    Publisher.Api.SteamAPI_ISteamMatchmaking_SetLobbyData = [](ISteamMatchmaking*, uint64, const char* Key, const char* Value) {
        LobbyData[Key] = Value; return true;
    };
    Publisher.Api.SteamAPI_ISteamMatchmaking_SetLobbyMemberData = [](ISteamMatchmaking*, uint64, const char* Key, const char* Value) {
        MemberData[Key] = Value;
    };
    Publisher.PublishLobby();
    for (const auto* Fields : {&LobbyData, &MemberData})
        for (const auto& Field : *Fields)
            Require(Field.second != C.Local && Field.second != C.Steam && Field.second != C.Group, "test_no_raw_identity");
    Require(!LobbyData.count("leader") && LobbyData.at("host") == HostId && MemberData.at("player") == PlayerTag(C, Session, C.Local),
        "test_discovery_metadata_privacy"); ++Controls;
    Transport Reader;
    Reader.Current = C; Reader.Current.Local = "fixture_b"; Reader.Current.Steam = std::to_string(Host + 1);
    Reader.GroupHash = GroupHash;
    Reader.Api.SteamAPI_ISteamMatchmaking_GetLobbyData = [](ISteamMatchmaking*, uint64, const char* Key) {
        return LobbyData.at(Key).c_str();
    };
    const auto Result = Reader.ReadCandidate(1);
    Require(Result && !Reader.LobbyHost && Result->Session == Session, "test_guest_initial_candidate"); ++Controls;
    Reader.ExpectedHostTag = Result->Host; Reader.Session = Result->Session; Reader.Lobby = 1;
    Reader.Api.SteamAPI_ISteamMatchmaking_GetLobbyOwner = [](ISteamMatchmaking*, uint64) { return Owner; };
    Require(Reader.LobbyValid(1) && Reader.LobbyHost == Host, "test_guest_resolved_owner"); ++Controls;
    const auto Member = ValidateMemberClaim(Reader.Current, Reader.Session, Reader.LobbyHost,
        [](const char* Key) { return MemberData.at(Key).c_str(); });
    Require(Member.State == MemberState::Valid && Member.Player == C.Leader, "test_guest_resolved_player"); ++Controls;
    ++Owner;
    Require(!Reader.LobbyValid(1), "test_guest_changed_owner"); ++Controls;
    return Controls;
}
unsigned TestConnectionDiagnostics()
{
    unsigned Controls = 0;
    for (const auto& Example : std::array<std::pair<const char*, const char*>, 8>{{
        {"", "none"}, {"Certificate failed for private-id", "certificate"}, {"Signaling timed out", "signaling"},
        {"SDR relay private-address", "relay"}, {"Connection timed out", "timeout"},
        {"Closed by peer private-id", "remote_closed"}, {"Remote endpoint unavailable", "other"},
        {"private-id\n127.0.0.1:1234", "other"}}})
        Require(strcmp(EndDebugKind(Example.first, strlen(Example.first)), Example.second) == 0, "test_debug_classification");
    ++Controls;
    std::array<char, 256> Unterminated; Unterminated.fill('x');
    memcpy(Unterminated.data() + 250, "relay", 5);
    Require(strcmp(EndDebugKind(Unterminated.data(), 200), "other") == 0, "test_debug_bounded_read"); ++Controls;
    SteamNetConnectionInfo_t End{};
    End.m_eState = k_ESteamNetworkingConnectionState_ProblemDetectedLocally; End.m_eEndReason = 5003; End.m_nFlags = 7;
    strcpy_s(End.m_szEndDebug, "Signaling timed out for private-id at private-address");
    ConnectionEndEvidence Queued; Queued.Observe(End);
    ConnectionDiagnostics D; D.Poll(nullptr, Queued);
    Require(!D.LastInfoValid && D.LastState == static_cast<int>(End.m_eState) && D.LastEndReason == 5003
        && D.LastFlags == 7 && strcmp(D.EndKind, "signaling") == 0, "test_missing_info_retains_queued_end"); ++Controls;
    SteamNetConnectionInfo_t Fresh = End;
    Fresh.m_eState = k_ESteamNetworkingConnectionState_ClosedByPeer; Fresh.m_eEndReason = 2001;
    strcpy_s(Fresh.m_szEndDebug, "Remote closed"); D.Poll(&Fresh, Queued);
    Require(D.LastInfoValid && D.LastState == static_cast<int>(Fresh.m_eState) && D.LastEndReason == 2001
        && strcmp(D.EndKind, "remote_closed") == 0, "test_current_end_overrides_queued"); ++Controls;
    ConnectionDiagnostics Unrelated; ConnectionEndEvidence Empty;
    Unrelated.Poll(nullptr, Empty);
    SteamNetConnectionInfo_t Live{}; Live.m_eState = k_ESteamNetworkingConnectionState_Connected;
    Unrelated.Poll(&Live, Queued);
    Require(Unrelated.LastInfoValid && Unrelated.LastState == static_cast<int>(Live.m_eState) && Unrelated.LastEndReason == 0
        && strcmp(Unrelated.EndKind, "none") == 0, "test_queued_end_does_not_override_live_info"); ++Controls;
    const CSteamID Fixture(1, k_EUniversePublic, k_EAccountTypeIndividual);
    SteamNetworkingIdentity Identity{}; Identity.SetSteamID64(Fixture.ConvertToUint64());
    D.Identity(true, Identity, Fixture.ConvertToUint64()); Require(D.IdentityAvailable && D.IdentityMatchesUser, "test_identity_matches");
    D.Identity(false, Identity, Fixture.ConvertToUint64()); Require(!D.IdentityAvailable && !D.IdentityMatchesUser, "test_identity_unavailable");
    D.Identity(true, Identity, Fixture.ConvertToUint64() + 1); Require(D.IdentityAvailable && !D.IdentityMatchesUser, "test_identity_mismatch"); ++Controls;
    return Controls;
}
int SelfTest()
{
    Require(Digest("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", "test_sha256");
    Require(Digest("Hi There", std::string(20, '\x0b')) == "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7", "test_hmac_rfc4231");
    Require(!EqualMac(std::string(64, '0'), std::string(63, '0') + "1"), "test_mac_compare");
    Require(!Token("bad\nvalue") && LowerHex(Nonce(), 32), "test_tokens");
    // Synthetic parser fixture only: no Steam interface or network operation is
    // initialized by --self-test, and this identity is never used for admission.
    const CSteamID FixtureIdentity(1, k_EUniversePublic, k_EAccountTypeIndividual);
    const std::string Base = "version=1\nrevision=7\nheartbeat=" + std::to_string(UnixNow())
        + "\ngroup_id=fixture_group\nleader_player_id=fixture_a\nlocal_player_id=fixture_a\nlocal_steam_id="
        + std::to_string(FixtureIdentity.ConvertToUint64())
        + "\nmember_1=fixture_a\nmember_2=fixture_b\nmember_count=2\nrequest_host=0\nhost_port=0\nstage=home\n";
    const auto Ready = CompletedContext(Base + "complete=1\n");
    Require(Ready && Ready->Members.size() == 2 && Ready->ExcludeSession == "0", "test_context_complete");
    Require(!CompletedContext(Base) && !CompletedContext(Base + "complete="), "test_context_partial");
    auto Denied = [](auto Function) { try { Function(); } catch (const Failure&) { return true; } return false; };
    Require(Denied([&] { CompletedContext(Base + "revision=8\ncomplete=1\n"); }), "test_context_duplicate");
    auto Stale = *Ready; Stale.Heartbeat = UnixNow() - 6;
    Require(Denied([&] { Fresh(Stale); }), "test_context_stale");
    std::string BadOwner = Base;
    BadOwner.replace(BadOwner.find("local_player_id=fixture_a"), 25, "local_player_id=fixture_b");
    const auto RequestAt = BadOwner.find("request_host=0"); BadOwner[RequestAt + 13] = '1';
    Require(Denied([&] { CompletedContext(BadOwner + "complete=1\n"); }), "test_context_leader");
    std::string Singleton = Base;
    Singleton.replace(Singleton.find("member_count=2"), 14, "member_count=1");
    Singleton.erase(Singleton.find("member_2=fixture_b\n"), std::string("member_2=fixture_b\n").size());
    Require(CompletedContext(Singleton + "complete=1\n")->Members.size() == 1, "test_context_singleton");
    std::string SingletonHost = Singleton;
    SingletonHost[SingletonHost.find("request_host=0") + 13] = '1';
    const auto SoloHost = CompletedContext(SingletonHost + "complete=1\n");
    Require(SoloHost && SoloHost->RequestHost && SoloHost->IsLeader() && SoloHost->Members.size() == 1,
        "test_context_singleton_host");
    std::string EmptyHost = SingletonHost;
    EmptyHost.replace(EmptyHost.find("member_count=1"), 14, "member_count=0");
    Require(Denied([&] { CompletedContext(EmptyHost + "complete=1\n"); }), "test_context_empty_host");
    std::string MissingLocal = SingletonHost;
    MissingLocal.replace(MissingLocal.find("local_player_id=fixture_a"), 25, "local_player_id=fixture_b");
    Require(Denied([&] { CompletedContext(MissingLocal + "complete=1\n"); }), "test_context_singleton_membership");
    auto Excluded = *Ready; Excluded.ExcludeSession = std::string(32, 'a');
    Require(!SameParty(*Ready, Excluded), "test_context_exclusion");
    const auto WriterControls = TestStatusWriter();
    const auto SoloControls = TestSoloHost(*SoloHost);
    const auto CandidateControls = TestLobbyCandidates(*Ready);
    const auto DiagnosticControls = TestConnectionDiagnostics();
    const auto MemberControls = TestMemberAdmission(*Ready);
    std::printf("[OSPLUS_PARTY_TRANSPORT] offline_self_test=passed crypto_controls=4 context_controls=10 status_writer_controls=%u candidate_controls=%u diagnostic_controls=%u member_controls=%u solo_controls=%u steam_initialized=0 listener_created=0\n", WriterControls, CandidateControls, DiagnosticControls, MemberControls, SoloControls);
    return 0;
}
}
int wmain(int argc, wchar_t** argv)
{
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    try
    {
        if (argc == 2 && std::wstring(argv[1]) == L"--self-test") return SelfTest();
        if (argc != 12 || std::wstring(argv[1]) != L"--run" || std::wstring(argv[2]) != L"--dll"
            || std::wstring(argv[4]) != L"--game-exe" || std::wstring(argv[6]) != L"--context" || std::wstring(argv[8]) != L"--status"
            || std::wstring(argv[10]) != L"--revision")
        { std::printf("[OSPLUS_PARTY_TRANSPORT] error=arguments no_session_started=1\n"); return 2; }
        Transport Instance;
        const std::wstring Revision(argv[11]);
        Require(Revision.find_first_not_of(L"0123456789") == std::wstring::npos, "expected_revision");
        std::string NarrowRevision;
        for (wchar_t C : Revision) NarrowRevision.push_back(static_cast<char>(C));
        return Instance.Run(argv[3], argv[5], argv[7], argv[9], Number(NarrowRevision));
    }
    catch (...) { std::printf("[OSPLUS_PARTY_TRANSPORT] error=offline_failure\n"); return 3; }
}
