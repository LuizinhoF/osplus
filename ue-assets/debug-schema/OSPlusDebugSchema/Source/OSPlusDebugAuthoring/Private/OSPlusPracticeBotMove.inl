// Authoritative walking through the same native modifier/input path as the
// local Practice movement bridge. The helper ticks only for a pending move;
// Lua receives one terminal event, never per-frame position updates.
bool AddMoveState(UBlueprint* BP)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& T)
    { if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, T)) return false; BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true; };
    if (!Add(TEXT("MoveActive"), Bool()) || !Add(TEXT("MoveController"), Object(AController::StaticClass()))) return false;
    for (auto* N : {TEXT("MoveGeneration"), TEXT("MoveDispatchGeneration"), TEXT("LastMoveGeneration"), TEXT("LastMoveResult"), TEXT("MoveTickCount")}) if (!Add(N, Int())) return false;
    for (auto* N : {TEXT("MoveElapsed"), TEXT("MoveStalled"), TEXT("MoveBestDistance"), TEXT("MoveDistance")}) if (!Add(N, Real())) return false;
    for (auto* N : {TEXT("MoveDestination"), TEXT("MoveModifiedInput")}) if (!Add(N, RangeVector())) return false;
    return true;
}

UEdGraphPin* MoveDistance(Builder& G, UEdGraphPin* Position)
{
    auto* Relative = G.Binary(TEXT("Subtract_VectorVector"), G.Get(TEXT("MoveDestination")), Position);
    auto* Axes = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); G.Link(Relative, G.Pin(Axes, TEXT("InVec")));
    auto* X = G.Pin(Axes, TEXT("X")); auto* Y = G.Pin(Axes, TEXT("Y"));
    auto* Square = G.Binary(TEXT("Add_DoubleDouble"), G.Binary(TEXT("Multiply_DoubleDouble"), X, X), G.Binary(TEXT("Multiply_DoubleDouble"), Y, Y));
    auto* Sqrt = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Sqrt")); G.Link(Square, G.Pin(Sqrt, TEXT("A"))); return Sqrt->GetReturnValuePin();
}

FString BuildMove(UBlueprint* BP)
{
    UEdGraph *StartGraph, *StopGraph, *TickGraph, *FinishGraph;
    auto* Start = Function(BP, TEXT("OSPlus_StartMove"), StartGraph); auto* Stop = Function(BP, TEXT("OSPlus_StopMove"), StopGraph);
    auto* Tick = Function(BP, TEXT("OSPlus_MoveTick"), TickGraph); auto* Finish = Function(BP, TEXT("OSPlus_FinishMove"), FinishGraph);
    if (!Start || !Stop || !Tick || !Finish) return TEXT("movement functions missing");
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Start->CreateUserDefinedPin(Axis, Real(), EGPD_Output);
    Start->CreateUserDefinedPin(TEXT("Generation"), Int(), EGPD_Output);
    Tick->CreateUserDefinedPin(TEXT("DeltaSeconds"), Real(), EGPD_Output);
    Finish->CreateUserDefinedPin(TEXT("Result"), Int(), EGPD_Output);
    auto* MoveEventGraph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("BotMoveEvents"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass()); FBlueprintEditorUtils::AddUbergraphPage(BP, MoveEventGraph);
    auto* Completed = Event(MoveEventGraph, TEXT("OSPlus_MoveFinished"));
    Completed->CreateUserDefinedPin(TEXT("Generation"), Int(), EGPD_Output); Completed->CreateUserDefinedPin(TEXT("Result"), Int(), EGPD_Output);
    FGraphNodeCreator<UK2Node_Event> TickCreator(*MoveEventGraph); auto* NativeTick = TickCreator.CreateNode();
    NativeTick->EventReference.SetExternalMember(TEXT("ReceiveTick"), AActor::StaticClass()); NativeTick->bOverrideFunction = true; TickCreator.Finalize();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    Builder S{BP, StopGraph}; S.MakeSelf(); auto* Success = S.Result(true);
    auto* Disable = S.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), S.Self); S.Literal(Disable, TEXT("bEnabled"), TEXT("false"));
    auto* Exec = S.Chain(S.Pin(Stop, UEdGraphSchema_K2::PN_Then), Disable);
    auto* Active = S.Node<UK2Node_IfThenElse>(); S.Link(Exec, Active->GetExecPin()); S.Link(S.Get(TEXT("MoveActive")), Active->GetConditionPin()); S.Link(Active->GetElsePin(), Success->GetExecPin());
    Exec = S.Set(Active->GetThenPin(), TEXT("MoveActive"), nullptr, TEXT("false"));
    auto* Bot = S.Get(TEXT("ConfiguredBot")); Exec = S.Guard(Exec, S.Valid(Bot), Success);
    auto* Movement = S.Get(TEXT("CharacterMovement"), ACharacter::StaticClass(), Bot); Exec = S.Guard(Exec, S.Valid(Movement), Success);
    auto* Remove = S.Call(UActorComponent::StaticClass(), TEXT("RemoveTickPrerequisiteActor"), Movement); S.Link(S.Self, S.Pin(Remove, TEXT("PrerequisiteActor"))); Exec = S.Chain(Exec, Remove);
    Exec = S.Guard(Exec, S.Call(AActor::StaticClass(), TEXT("HasAuthority"), Bot)->GetReturnValuePin(), Success);
    Exec = S.Guard(Exec, S.Binary(TEXT("EqualEqual_ObjectObject"), S.Call(APawn::StaticClass(), TEXT("GetController"), Bot)->GetReturnValuePin(), S.Get(TEXT("MoveController"))), Success);
    Exec = S.Chain(Exec, S.Call(APawn::StaticClass(), TEXT("ConsumeMovementInputVector"), Bot));
    Exec = S.Chain(Exec, S.Call(UMovementComponent::StaticClass(), TEXT("StopMovementImmediately"), Movement)); S.Link(Exec, Success->GetExecPin());

    Builder F{BP, FinishGraph}; F.MakeSelf(); auto* Finished = F.Result(true);
    Exec = F.Guard(F.Pin(Finish, UEdGraphSchema_K2::PN_Then), F.Get(TEXT("MoveActive")), Finished);
    Exec = F.Set(Exec, TEXT("LastMoveGeneration"), F.Get(TEXT("MoveGeneration"))); Exec = F.Set(Exec, TEXT("LastMoveResult"), F.Pin(Finish, TEXT("Result")));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Exec = F.Chain(Exec, F.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopMove"), F.Self));
    auto* Emit = F.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_MoveFinished"), F.Self);
    F.Link(F.Get(TEXT("LastMoveGeneration")), F.Pin(Emit, TEXT("Generation"))); F.Link(F.Get(TEXT("LastMoveResult")), F.Pin(Emit, TEXT("Result")));
    Exec = F.Chain(Exec, Emit); F.Link(Exec, Finished->GetExecPin());

    Builder A{BP, StartGraph}; A.MakeSelf(); auto* Fail = A.Result(false); auto* Started = A.Result(true);
    Exec = A.BotReady(A.Current(A.Pin(Start, UEdGraphSchema_K2::PN_Then), Fail), Fail);
    Exec = A.Guard(Exec, A.Not(A.Get(TEXT("MoveActive"))), Fail);
    Exec = A.Guard(Exec, A.Binary(TEXT("Greater_IntInt"), A.Pin(Start, TEXT("Generation")), nullptr, TEXT("0")), Fail);
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Exec = A.Bounded(Exec, A.Pin(Start, Axis), TEXT("-20000"), TEXT("20000"), Fail);
    Bot = A.Get(TEXT("ConfiguredBot")); Movement = A.Get(TEXT("CharacterMovement"), ACharacter::StaticClass(), Bot);
    auto* Owner = A.Call(APawn::StaticClass(), TEXT("GetController"), Bot)->GetReturnValuePin();
    Exec = A.Guard(Exec, A.Valid(Owner), Fail); Exec = A.Guard(Exec, A.Call(AActor::StaticClass(), TEXT("HasAuthority"), Owner)->GetReturnValuePin(), Fail); Exec = A.Guard(Exec, A.Valid(Movement), Fail);
    Exec = A.Set(Exec, TEXT("MoveController"), Owner); Exec = A.Set(Exec, TEXT("MoveDestination"), A.Vector(Start, TEXT("")));
    Exec = A.Set(Exec, TEXT("MoveGeneration"), A.Pin(Start, TEXT("Generation"))); Exec = A.Set(Exec, TEXT("LastMoveResult"), nullptr, TEXT("0"));
    Exec = A.Set(Exec, TEXT("MoveElapsed"), nullptr, TEXT("0")); Exec = A.Set(Exec, TEXT("MoveStalled"), nullptr, TEXT("0"));
    Exec = A.Set(Exec, TEXT("MoveBestDistance"), MoveDistance(A, A.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), Bot)->GetReturnValuePin()));
    auto* Before = A.Call(UActorComponent::StaticClass(), TEXT("AddTickPrerequisiteActor"), Movement); A.Link(A.Self, A.Pin(Before, TEXT("PrerequisiteActor"))); Exec = A.Chain(Exec, Before);
    Exec = A.Set(Exec, TEXT("MoveActive"), nullptr, TEXT("true"));
    auto* Enable = A.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), A.Self); A.Literal(Enable, TEXT("bEnabled"), TEXT("true")); Exec = A.Chain(Exec, Enable); A.Link(Exec, Started->GetExecPin());

    Builder T{BP, TickGraph}; T.MakeSelf(); auto* Inactive = T.Result(false); auto* Invalid = T.Result(false);
    Exec = T.Guard(T.Pin(Tick, UEdGraphSchema_K2::PN_Then), T.Get(TEXT("MoveActive")), Inactive);
    Exec = T.BotReady(T.Current(Exec, Invalid), Invalid); Bot = T.Get(TEXT("ConfiguredBot"));
    Exec = T.Guard(Exec, T.Valid(T.Get(TEXT("MoveController"))), Invalid);
    Exec = T.Guard(Exec, T.Binary(TEXT("EqualEqual_ObjectObject"), T.Call(APawn::StaticClass(), TEXT("GetController"), Bot)->GetReturnValuePin(), T.Get(TEXT("MoveController"))), Invalid);
    Exec = T.Guard(Exec, T.Call(AActor::StaticClass(), TEXT("HasAuthority"), T.Get(TEXT("MoveController")))->GetReturnValuePin(), Invalid);
    Exec = T.Bounded(Exec, T.Pin(Tick, TEXT("DeltaSeconds")), TEXT("0"), TEXT("30"), Invalid);
    Exec = T.Set(Exec, TEXT("MoveTickCount"), T.Binary(TEXT("Add_IntInt"), T.Get(TEXT("MoveTickCount")), nullptr, TEXT("1")));
    Exec = T.Set(Exec, TEXT("MoveElapsed"), T.Binary(TEXT("Add_DoubleDouble"), T.Get(TEXT("MoveElapsed")), T.Pin(Tick, TEXT("DeltaSeconds"))));
    auto* Origin = T.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), Bot)->GetReturnValuePin();
    Exec = T.Set(Exec, TEXT("MoveDistance"), MoveDistance(T, Origin));
    auto FinishResult = [&T,BP](UEdGraphPin* From, int32 Result)
    { auto* N = T.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_FinishMove"), T.Self); T.Literal(N, TEXT("Result"), *FString::FromInt(Result)); return T.Chain(From, N); };
    auto BranchFinish = [&T,&FinishResult,Inactive](UEdGraphPin* From, UEdGraphPin* Condition, int32 Result)
    { auto* B = T.Node<UK2Node_IfThenElse>(); T.Link(From, B->GetExecPin()); T.Link(Condition, B->GetConditionPin()); T.Link(FinishResult(B->GetThenPin(),Result), Inactive->GetExecPin()); return B->GetElsePin(); };
    Exec = BranchFinish(Exec, T.Binary(TEXT("LessEqual_DoubleDouble"), T.Get(TEXT("MoveDistance")), nullptr, TEXT("30")), 1);
    Exec = BranchFinish(Exec, T.Binary(TEXT("GreaterEqual_DoubleDouble"), T.Get(TEXT("MoveElapsed")), nullptr, TEXT("20")), 3);
    auto* Progress = T.Node<UK2Node_IfThenElse>(); T.Link(Exec, Progress->GetExecPin());
    T.Link(T.Binary(TEXT("Less_DoubleDouble"), T.Get(TEXT("MoveDistance")), T.Binary(TEXT("Subtract_DoubleDouble"), T.Get(TEXT("MoveBestDistance")), nullptr, TEXT("5"))), Progress->GetConditionPin());
    auto* Improved = T.Set(Progress->GetThenPin(), TEXT("MoveBestDistance"), T.Get(TEXT("MoveDistance"))); Improved = T.Set(Improved, TEXT("MoveStalled"), nullptr, TEXT("0"));
    auto* Stalled = T.Set(Progress->GetElsePin(), TEXT("MoveStalled"), T.Binary(TEXT("Add_DoubleDouble"), T.Get(TEXT("MoveStalled")), T.Pin(Tick, TEXT("DeltaSeconds"))));
    auto* Join = T.Set(nullptr, TEXT("MoveDispatchGeneration"), T.Get(TEXT("MoveGeneration"))); auto* JoinIn = Join->GetOwningNode()->FindPin(UEdGraphSchema_K2::PN_Execute); T.Link(Improved, JoinIn); T.Link(Stalled, JoinIn);
    Exec = BranchFinish(Join, T.Binary(TEXT("GreaterEqual_DoubleDouble"), T.Get(TEXT("MoveStalled")), nullptr, TEXT("2")), 2);
    auto* OriginAxes = T.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); T.Link(Origin, T.Pin(OriginAxes, TEXT("InVec")));
    auto* DestAxes = T.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); T.Link(T.Get(TEXT("MoveDestination")), T.Pin(DestAxes, TEXT("InVec")));
    auto* Planar = T.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector")); T.Link(T.Pin(DestAxes,TEXT("X")),T.Pin(Planar,TEXT("X"))); T.Link(T.Pin(DestAxes,TEXT("Y")),T.Pin(Planar,TEXT("Y"))); T.Link(T.Pin(OriginAxes,TEXT("Z")),T.Pin(Planar,TEXT("Z")));
    auto* Direction = T.Call(UKismetMathLibrary::StaticClass(), TEXT("GetDirectionUnitVector")); T.Link(Origin,T.Pin(Direction,TEXT("From")));T.Link(Planar->GetReturnValuePin(),T.Pin(Direction,TEXT("To")));
    Exec = T.Set(Exec, TEXT("MoveModifiedInput"), Direction->GetReturnValuePin());
    FGraphNodeCreator<UK2Node_Message> ModifierCreator(*TickGraph); auto* Modifier = ModifierCreator.CreateNode();
    Modifier->SetFromFunction(URespondsToExternalMoveModifiers::StaticClass()->FindFunctionByName(TEXT("ApplyModifiedMove"))); ModifierCreator.Finalize();
    T.Link(Bot,T.Pin(Modifier,UEdGraphSchema_K2::PN_Self)); T.Link(T.Get(TEXT("MoveModifiedInput")),T.Pin(Modifier,TEXT("CurrentMove"))); Exec = T.Chain(Exec,Modifier);
    // Native modifier hooks may cancel/reconfigure this helper synchronously.
    Exec = T.Guard(Exec,T.Get(TEXT("MoveActive")),Inactive); Exec = T.Guard(Exec,T.Binary(TEXT("EqualEqual_IntInt"),T.Get(TEXT("MoveGeneration")),T.Get(TEXT("MoveDispatchGeneration"))),Inactive);
    Exec = T.BotReady(T.Current(Exec,Invalid),Invalid);
    Exec = T.Guard(Exec,T.Valid(T.Get(TEXT("MoveController"))),Invalid);
    Exec = T.Guard(Exec,T.Binary(TEXT("EqualEqual_ObjectObject"),T.Call(APawn::StaticClass(),TEXT("GetController"),Bot)->GetReturnValuePin(),T.Get(TEXT("MoveController"))),Invalid);
    Exec = T.Guard(Exec,T.Call(AActor::StaticClass(),TEXT("HasAuthority"),T.Get(TEXT("MoveController")))->GetReturnValuePin(),Invalid);
    auto* Input = T.Call(APawn::StaticClass(),TEXT("AddMovementInput"),Bot); T.Link(T.Get(TEXT("MoveModifiedInput")),T.Pin(Input,TEXT("WorldDirection"))); T.Literal(Input,TEXT("ScaleValue"),TEXT("1.0"));T.Literal(Input,TEXT("bForce"),TEXT("false")); Exec = T.Chain(Exec,Input);T.Link(Exec,Inactive->GetExecPin());
    auto* InvalidIn=Invalid->GetExecPin(); auto InvalidEdges=InvalidIn->LinkedTo;InvalidIn->BreakAllPinLinks();
    auto* FinishInvalid=T.Call(BP->SkeletonGeneratedClass,TEXT("OSPlus_FinishMove"),T.Self);T.Literal(FinishInvalid,TEXT("Result"),TEXT("4"));for(auto* Edge:InvalidEdges)T.Link(Edge,FinishInvalid->GetExecPin());T.Link(FinishInvalid->GetThenPin(),InvalidIn);

    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder E{BP,MoveEventGraph};E.MakeSelf();auto* Dispatch=E.Call(BP->SkeletonGeneratedClass,TEXT("OSPlus_MoveTick"),E.Self);E.Link(E.Pin(NativeTick,TEXT("DeltaSeconds")),E.Pin(Dispatch,TEXT("DeltaSeconds")));E.Chain(E.Pin(NativeTick,UEdGraphSchema_K2::PN_Then),Dispatch);
    for(auto* G:{&S,&F,&A,&T,&E})if(!G->OK)return G->Error;
    return FString();
}
