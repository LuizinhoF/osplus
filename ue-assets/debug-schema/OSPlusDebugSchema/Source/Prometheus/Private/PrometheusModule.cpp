#include "Modules/ModuleManager.h"
#include "ErrorResponseV1.h"
#include "MatchmakingStatusV2Union.h"

// Source: game UHTHeaderDump produced 2026-09-06 at 21:03:54.
// Structs, enums, and delegate declarations retain the generated types/order.
// The dumper forces Blueprint visibility; those macros are authoring affordances,
// not a claim to reproduce the original native reflection flags. Category metadata
// was added for plugin UHT requirements. The model classes are deliberately partial.
//
// These offsets are checked against the 2026-09-05 Practice object dump.
// Total sizes follow the observed field offsets/alignment and adjacent struct
// parameter offsets; these assertions verify the editor's resulting C++ layout.
// They do not prove runtime callback compatibility or native class ABI equivalence.
static_assert(sizeof(FString) == 0x10, "Expected Win64 FString layout");
static_assert(sizeof(EMatchmakingStateV2) == 1, "Generated enum is uint8");
static_assert(sizeof(EErrorResponseV1Code) == 1, "Generated enum is uint8");

static_assert(sizeof(FMatchmakingResponseV2Idle) == 0x20, "Idle layout mismatch");
static_assert(sizeof(FMatchmakingResponseV2Queued) == 0x30, "Queued layout mismatch");
static_assert(sizeof(FMatchmakingResponseV2FoundMatch) == 0x50, "FoundMatch layout mismatch");
static_assert(sizeof(FMatchmakingResponseV2StartingGame) == 0x40, "StartingGame layout mismatch");
static_assert(sizeof(FMatchmakingResponseV2InGame) == 0x68, "InGame layout mismatch");
static_assert(sizeof(FMatchmakingStatusV2Union) == 0x150, "Status union layout mismatch");
static_assert(sizeof(FErrorResponseV1) == 0x58, "Error response layout mismatch");

static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, State) == 0x00, "State offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, Idle) == 0x08, "Idle offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, Queued) == 0x28, "Queued offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, FoundMatch) == 0x58, "FoundMatch offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, StartingGame) == 0xA8, "StartingGame offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingStatusV2Union, InGame) == 0xE8, "InGame offset mismatch");

static_assert(STRUCT_OFFSET(FMatchmakingResponseV2FoundMatch, PlayerIsReady) == 0x40, "Ready bool offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingResponseV2FoundMatch, TotalPlayersReady) == 0x44, "Ready count offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingResponseV2FoundMatch, TotalPlayersNeeded) == 0x48, "Needed count offset mismatch");
static_assert(STRUCT_OFFSET(FMatchmakingResponseV2InGame, GameServerPort) == 0x60, "Server port offset mismatch");

static_assert(STRUCT_OFFSET(FErrorResponseV1, code) == 0x20, "Error code offset mismatch");
static_assert(STRUCT_OFFSET(FErrorResponseV1, Error_user_title) == 0x28, "Error title offset mismatch");
static_assert(STRUCT_OFFSET(FErrorResponseV1, Error_user_msg) == 0x38, "Error message offset mismatch");
static_assert(STRUCT_OFFSET(FErrorResponseV1, Trace_id) == 0x48, "Trace ID offset mismatch");

static_assert(static_cast<uint8>(EErrorResponseV1Code::SugarErrorServiceMaintenance) == 196, "Error enum gap mismatch");
static_assert(static_cast<uint8>(EErrorResponseV1Code::NameChangeTooSoon) == 210, "Error enum gap mismatch");
static_assert(static_cast<uint8>(EErrorResponseV1Code::DiscordAccountInUse) == 214, "Error enum end mismatch");

IMPLEMENT_MODULE(FDefaultModuleImpl, Prometheus)
