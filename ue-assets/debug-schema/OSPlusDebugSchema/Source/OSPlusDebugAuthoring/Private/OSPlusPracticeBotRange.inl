// Included inside PracticeBotRules. All emitted nodes call stock Engine math,
// actor getters, and Character movement delegates; there is no runtime C++.
// Lua prepares native targeting dimensions and rejects unsupported geometry.
FEdGraphPinType RangeVector()
{ return Type(UEdGraphSchema_K2::PC_Struct, TBaseStructure<FVector>::Get()); }

bool AddRangeState(UBlueprint* BP)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& T)
    { if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, T)) return false; BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true; };
    for (auto* N : {TEXT("RangeActive"), TEXT("RangeInside"), TEXT("RangeWarning"), TEXT("RangeSampleInside"), TEXT("RangeSampleWarning")}) if (!Add(N, Bool())) return false;
    for (auto* N : {TEXT("RangeGeneration"), TEXT("RangeSlot"), TEXT("RangeShape"), TEXT("RangeEpisode"), TEXT("RangeRevision"), TEXT("RangeCoreMovementCount"), TEXT("RangeBotMovementCount"), TEXT("RangeEventCount"), TEXT("LastRangeEdge"), TEXT("LastRangeEpisode"), TEXT("LastRangeRevision")}) if (!Add(N, Int())) return false;
    for (auto* N : {TEXT("RangeSizeX"), TEXT("RangeSizeY"), TEXT("RangeForwardOffset"), TEXT("RangeLeadSeconds")}) if (!Add(N, Real())) return false;
    for (auto* N : {TEXT("RangeLastCoreLocation"), TEXT("RangeLastBotLocation"), TEXT("RangeLastVelocity"), TEXT("RangeForecastLocation"), TEXT("RangeAimDirection")}) if (!Add(N, RangeVector())) return false;
    return Add(TEXT("RangeCore"), Object(APMRockCharacter::StaticClass()));
}

template<class T> UEdGraphPin* RangeBind(Builder& G, UEdGraphPin* Exec, UEdGraphPin* Target, const TCHAR* Handler,
    const TCHAR* PropertyName = TEXT("OnCharacterMovementUpdated"), UClass* OwnerClass = nullptr)
{
    OwnerClass = OwnerClass ? OwnerClass : ACharacter::StaticClass();
    auto* Property = FindFProperty<FMulticastDelegateProperty>(OwnerClass, PropertyName);
    if (!Property || !Property->SignatureFunction) { G.OK = false; G.Error += TEXT("Character movement delegate absent; "); return Exec; }
    FGraphNodeCreator<T> Creator(*G.Graph); auto* N = Creator.CreateNode(); N->SetFromProperty(Property, false, OwnerClass); Creator.Finalize();
    G.Link(Target, G.Pin(N, UEdGraphSchema_K2::PN_Self)); G.Link(Exec, G.Pin(N, UEdGraphSchema_K2::PN_Execute));
    auto* Delegate = G.Node<UK2Node_CreateDelegate>(); G.Link(G.Self, Delegate->GetObjectInPin()); G.Link(Delegate->GetDelegateOutPin(), N->GetDelegatePin()); Delegate->SetFunction(Handler);
    return G.Pin(N, UEdGraphSchema_K2::PN_Then);
}

UEdGraphPin* RangeEmit(Builder& G, UEdGraphPin* Exec, int32 Edge)
{
    // Complete state is written before the event; Lua may stop the observer
    // synchronously when consuming it. Callers do no work after this emit.
    auto* N = G.Call(G.BP->SkeletonGeneratedClass, TEXT("OSPlus_RangeEvent"), G.Self);
    G.Link(G.Get(TEXT("RangeGeneration")), G.Pin(N, TEXT("Generation"))); G.Link(G.Get(TEXT("RangeCore")), G.Pin(N, TEXT("Core")));
    G.Link(G.Get(TEXT("RangeEpisode")), G.Pin(N, TEXT("Episode"))); G.Literal(N, TEXT("Edge"), *FString::FromInt(Edge)); G.Link(G.Get(TEXT("RangeRevision")), G.Pin(N, TEXT("Revision")));
    return G.Chain(Exec, N);
}

FString BuildRange(UBlueprint* BP)
{
    UEdGraph *ArmGraph, *StopGraph, *ContainsGraph, *UpdateGraph;
    auto* Arm = Function(BP, TEXT("OSPlus_ArmRange"), ArmGraph); auto* Stop = Function(BP, TEXT("OSPlus_StopRange"), StopGraph);
    auto* Contains = Function(BP, TEXT("OSPlus_RangeContains"), ContainsGraph); auto* Update = Function(BP, TEXT("OSPlus_RangeUpdate"), UpdateGraph);
    if (!Arm || !Stop || !Contains || !Update) return TEXT("range functions absent");
    Arm->CreateUserDefinedPin(TEXT("Core"), Object(APMRockCharacter::StaticClass()), EGPD_Output);
    for (auto* N : {TEXT("Generation"), TEXT("NativeSlot"), TEXT("Shape")}) Arm->CreateUserDefinedPin(N, Int(), EGPD_Output);
    for (auto* N : {TEXT("SizeX"), TEXT("SizeY"), TEXT("ForwardOffset"), TEXT("LeadSeconds")}) Arm->CreateUserDefinedPin(N, Real(), EGPD_Output);
    for (auto* N : {TEXT("Position"), TEXT("Origin"), TEXT("Direction")}) Contains->CreateUserDefinedPin(N, RangeVector(), EGPD_Output);
    Update->CreateUserDefinedPin(TEXT("Baseline"), Bool(), EGPD_Output);
    auto* RangeEvents = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("BotRangeEvents"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass()); FBlueprintEditorUtils::AddUbergraphPage(BP, RangeEvents);
    auto* Movement = FindFProperty<FMulticastDelegateProperty>(ACharacter::StaticClass(), TEXT("OnCharacterMovementUpdated"));
    if (!Movement || !Movement->SignatureFunction) return TEXT("real movement delegate absent");
    auto* CoreMoved = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 0), RangeEvents, TEXT("OSPlus_RangeCoreMoved"), Movement->SignatureFunction, false);
    auto* BotMoved = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 1000), RangeEvents, TEXT("OSPlus_RangeBotMoved"), Movement->SignatureFunction, false);
    auto* Knockback = FindFProperty<FMulticastDelegateProperty>(APMRockCharacter::StaticClass(), TEXT("OnRockKnockedBack"));
    if (!Knockback || !Knockback->SignatureFunction) return TEXT("exact Core knockback delegate absent");
    auto* Redirected = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 2000), RangeEvents, TEXT("OSPlus_RangeCoreRedirected"), Knockback->SignatureFunction, false);
    auto* EdgeEvent = Event(RangeEvents, TEXT("OSPlus_RangeEvent"));
    for (auto* N : {TEXT("Generation"), TEXT("Episode"), TEXT("Edge"), TEXT("Revision")}) EdgeEvent->CreateUserDefinedPin(N, Int(), EGPD_Output);
    EdgeEvent->CreateUserDefinedPin(TEXT("Core"), Object(ACharacter::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    // Exact planar footprint from scalar prepared extents. For rectangles SizeX
    // and SizeY are half dimensions; circles use SizeX radius; arcs use SizeX
    // radius and SizeY half-angle degrees. The Core center is the tested point.
    Builder C{BP, ContainsGraph}; C.MakeSelf();
    auto* Origin = C.Pin(Contains, TEXT("Origin")); auto* Pos = C.Pin(Contains, TEXT("Position")); auto* Dir = C.Pin(Contains, TEXT("Direction"));
    auto* Relative = C.Binary(TEXT("Subtract_VectorVector"), Pos, Origin);
    auto* Axes = C.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); C.Link(Relative, C.Pin(Axes, TEXT("InVec")));
    auto* Planar = C.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector")); C.Link(C.Pin(Axes, TEXT("X")), C.Pin(Planar, TEXT("X"))); C.Link(C.Pin(Axes, TEXT("Y")), C.Pin(Planar, TEXT("Y")));
    auto* Offset = C.Binary(TEXT("Multiply_VectorFloat"), Dir, C.Get(TEXT("RangeForwardOffset")));
    auto* Local = C.Binary(TEXT("Subtract_VectorVector"), Planar->GetReturnValuePin(), Offset);
    auto* DirAxes = C.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); C.Link(Dir, C.Pin(DirAxes, TEXT("InVec")));
    auto* Right = C.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector"));
    auto* MinusY = C.Binary(TEXT("Multiply_DoubleDouble"), C.Pin(DirAxes, TEXT("Y")), nullptr, TEXT("-1")); C.Link(MinusY, C.Pin(Right, TEXT("X"))); C.Link(C.Pin(DirAxes, TEXT("X")), C.Pin(Right, TEXT("Y")));
    auto* X = C.Binary(TEXT("Dot_VectorVector"), Local, Dir); auto* Y = C.Binary(TEXT("Dot_VectorVector"), Local, Right->GetReturnValuePin());
    auto Abs = [&C](UEdGraphPin* V) { auto* N = C.Call(UKismetMathLibrary::StaticClass(), TEXT("Abs")); C.Link(V, C.Pin(N, TEXT("A"))); return N->GetReturnValuePin(); };
    auto* Rect = C.Binary(TEXT("BooleanAND"), C.Binary(TEXT("LessEqual_DoubleDouble"), Abs(X), C.Get(TEXT("RangeSizeX"))), C.Binary(TEXT("LessEqual_DoubleDouble"), Abs(Y), C.Get(TEXT("RangeSizeY"))));
    auto* Sq = C.Binary(TEXT("Add_DoubleDouble"), C.Binary(TEXT("Multiply_DoubleDouble"), X, X), C.Binary(TEXT("Multiply_DoubleDouble"), Y, Y));
    auto* Circle = C.Binary(TEXT("LessEqual_DoubleDouble"), Sq, C.Binary(TEXT("Multiply_DoubleDouble"), C.Get(TEXT("RangeSizeX")), C.Get(TEXT("RangeSizeX"))));
    auto* HalfCos = C.Call(UKismetMathLibrary::StaticClass(), TEXT("DegCos")); C.Link(C.Get(TEXT("RangeSizeY")), C.Pin(HalfCos, TEXT("A")));
    auto* Length = C.Call(UKismetMathLibrary::StaticClass(), TEXT("Sqrt")); C.Link(Sq, C.Pin(Length, TEXT("A")));
    // Dot >= length*cos handles arc half-angles on both sides of 90 degrees
    // without squaring away the forward/backward distinction.
    auto* Arc = C.Binary(TEXT("BooleanAND"), Circle, C.Binary(TEXT("GreaterEqual_DoubleDouble"), X, C.Binary(TEXT("Multiply_DoubleDouble"), Length->GetReturnValuePin(), HalfCos->GetReturnValuePin())));
    auto* IsRect = C.Node<UK2Node_IfThenElse>(); C.Link(C.Pin(Contains, UEdGraphSchema_K2::PN_Then), IsRect->GetExecPin()); C.Link(C.Binary(TEXT("EqualEqual_IntInt"), C.Get(TEXT("RangeShape")), nullptr, TEXT("0")), IsRect->GetConditionPin());
    C.Link(IsRect->GetThenPin(), C.Pin(C.Result(false, Rect), UEdGraphSchema_K2::PN_Execute));
    auto* IsCircle = C.Node<UK2Node_IfThenElse>(); C.Link(IsRect->GetElsePin(), IsCircle->GetExecPin()); C.Link(C.Binary(TEXT("EqualEqual_IntInt"), C.Get(TEXT("RangeShape")), nullptr, TEXT("1")), IsCircle->GetConditionPin());
    C.Link(IsCircle->GetThenPin(), C.Pin(C.Result(false, Circle), UEdGraphSchema_K2::PN_Execute)); C.Link(IsCircle->GetElsePin(), C.Pin(C.Result(false, Arc), UEdGraphSchema_K2::PN_Execute));
    // Result pins establish the function's bool return signature. Rebuild the
    // skeleton before authoring call nodes that consume that return value.
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    // Declare both bool return signatures before any cross-function call
    // nodes are allocated. The skeleton does not infer a return from inputs.
    Builder U{BP, UpdateGraph}; U.MakeSelf(); auto* Inactive = U.Result(false); auto* Retire = U.Result(false);

    // Targeted removals, never ClearAll: only this helper's own two bindings.
    Builder S{BP, StopGraph}; S.MakeSelf(); auto* Success = S.Result(true);
    auto* Exec = S.Set(S.Pin(Stop, UEdGraphSchema_K2::PN_Then), TEXT("RangeActive"), nullptr, TEXT("false"));
    Exec = S.Set(Exec, TEXT("RangeWarning"), nullptr, TEXT("false"));
    auto* CoreValid = S.Node<UK2Node_IfThenElse>(); S.Link(Exec, CoreValid->GetExecPin()); S.Link(S.Valid(S.Get(TEXT("RangeCore"))), CoreValid->GetConditionPin());
    auto* AfterCore = S.Set(nullptr, TEXT("RangeSampleWarning"), nullptr, TEXT("false")); auto* AfterCoreIn = AfterCore->GetOwningNode()->FindPin(UEdGraphSchema_K2::PN_Execute);
    S.Link(CoreValid->GetElsePin(), AfterCoreIn);
    auto* UnbindCore = RangeBind<UK2Node_RemoveDelegate>(S, CoreValid->GetThenPin(), S.Get(TEXT("RangeCore")), TEXT("OSPlus_RangeCoreMoved"));
    UnbindCore = RangeBind<UK2Node_RemoveDelegate>(S, UnbindCore, S.Get(TEXT("RangeCore")), TEXT("OSPlus_RangeCoreRedirected"), TEXT("OnRockKnockedBack"), APMRockCharacter::StaticClass()); S.Link(UnbindCore, AfterCoreIn);
    auto* BotValid = S.Node<UK2Node_IfThenElse>(); S.Link(AfterCore, BotValid->GetExecPin()); S.Link(S.Valid(S.Get(TEXT("ConfiguredBot"))), BotValid->GetConditionPin());
    S.Link(BotValid->GetElsePin(), S.Pin(Success, UEdGraphSchema_K2::PN_Execute)); S.Link(RangeBind<UK2Node_RemoveDelegate>(S, BotValid->GetThenPin(), S.Get(TEXT("ConfiguredBot")), TEXT("OSPlus_RangeBotMoved")), S.Pin(Success, UEdGraphSchema_K2::PN_Execute));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    Builder A{BP, ArmGraph}; A.MakeSelf(); auto* Fail = A.Result(false);
    Exec = A.BotReady(A.Current(A.Pin(Arm, UEdGraphSchema_K2::PN_Then), Fail), Fail);
    auto* Core = A.Pin(Arm, TEXT("Core")); Exec = A.Guard(Exec, A.Valid(Core), Fail);
    Exec = A.Guard(Exec, A.Call(AActor::StaticClass(), TEXT("HasAuthority"), Core)->GetReturnValuePin(), Fail);
    Exec = A.Guard(Exec, A.Binary(TEXT("EqualEqual_ObjectObject"), A.Call(AActor::StaticClass(), TEXT("GetLevel"), Core)->GetReturnValuePin(), A.Call(AActor::StaticClass(), TEXT("GetLevel"), A.Self)->GetReturnValuePin()), Fail);
    Exec = A.Guard(Exec, A.Binary(TEXT("Greater_IntInt"), A.Pin(Arm, TEXT("Generation")), nullptr, TEXT("0")), Fail);
    Exec = A.Guard(Exec, A.Binary(TEXT("GreaterEqual_IntInt"), A.Pin(Arm, TEXT("NativeSlot")), nullptr, TEXT("1")), Fail); Exec = A.Guard(Exec, A.Binary(TEXT("LessEqual_IntInt"), A.Pin(Arm, TEXT("NativeSlot")), nullptr, TEXT("4")), Fail);
    Exec = A.Guard(Exec, A.Binary(TEXT("GreaterEqual_IntInt"), A.Pin(Arm, TEXT("Shape")), nullptr, TEXT("0")), Fail); Exec = A.Guard(Exec, A.Binary(TEXT("LessEqual_IntInt"), A.Pin(Arm, TEXT("Shape")), nullptr, TEXT("2")), Fail);
    Exec = A.Bounded(Exec, A.Pin(Arm, TEXT("SizeX")), TEXT("0.001"), TEXT("10000"), Fail); Exec = A.Bounded(Exec, A.Pin(Arm, TEXT("SizeY")), TEXT("0"), TEXT("10000"), Fail);
    Exec = A.Bounded(Exec, A.Pin(Arm, TEXT("ForwardOffset")), TEXT("-10000"), TEXT("10000"), Fail); Exec = A.Bounded(Exec, A.Pin(Arm, TEXT("LeadSeconds")), TEXT("0"), TEXT("10"), Fail);
    auto* CircleOrWidth = A.Binary(TEXT("BooleanOR"), A.Binary(TEXT("EqualEqual_IntInt"), A.Pin(Arm,TEXT("Shape")), nullptr,TEXT("1")), A.Binary(TEXT("Greater_DoubleDouble"),A.Pin(Arm,TEXT("SizeY")),nullptr,TEXT("0")));
    Exec = A.Guard(Exec,CircleOrWidth,Fail);
    auto* NotArcOrValidAngle = A.Binary(TEXT("BooleanOR"),A.Not(A.Binary(TEXT("EqualEqual_IntInt"),A.Pin(Arm,TEXT("Shape")),nullptr,TEXT("2"))),A.Binary(TEXT("LessEqual_DoubleDouble"),A.Pin(Arm,TEXT("SizeY")),nullptr,TEXT("180")));
    Exec = A.Guard(Exec,NotArcOrValidAngle,Fail);
    Exec = A.Chain(Exec, A.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopRange"), A.Self));
    for (const auto& Pair : TArray<TPair<const TCHAR*, const TCHAR*>>{{TEXT("RangeCore"), TEXT("Core")}, {TEXT("RangeGeneration"), TEXT("Generation")}, {TEXT("RangeSlot"), TEXT("NativeSlot")}, {TEXT("RangeShape"), TEXT("Shape")}, {TEXT("RangeSizeX"), TEXT("SizeX")}, {TEXT("RangeSizeY"), TEXT("SizeY")}, {TEXT("RangeForwardOffset"), TEXT("ForwardOffset")}, {TEXT("RangeLeadSeconds"), TEXT("LeadSeconds")}}) Exec = A.Set(Exec, Pair.Key, A.Pin(Arm, Pair.Value));
    Exec = A.Set(Exec, TEXT("RangeEpisode"), nullptr, TEXT("0")); Exec = A.Set(Exec, TEXT("RangeRevision"), nullptr, TEXT("1")); Exec = A.Set(Exec, TEXT("RangeInside"), nullptr, TEXT("false")); Exec = A.Set(Exec, TEXT("RangeWarning"), nullptr, TEXT("false")); Exec = A.Set(Exec, TEXT("RangeActive"), nullptr, TEXT("true"));
    auto* Baseline = A.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_RangeUpdate"), A.Self); A.Literal(Baseline, TEXT("Baseline"), TEXT("true")); Exec = A.Chain(Exec, Baseline);
    Exec = RangeBind<UK2Node_AddDelegate>(A, Exec, A.Get(TEXT("RangeCore")), TEXT("OSPlus_RangeCoreMoved")); Exec = RangeBind<UK2Node_AddDelegate>(A, Exec, A.Get(TEXT("ConfiguredBot")), TEXT("OSPlus_RangeBotMoved"));
    Exec = RangeBind<UK2Node_AddDelegate>(A, Exec, A.Get(TEXT("RangeCore")), TEXT("OSPlus_RangeCoreRedirected"), TEXT("OnRockKnockedBack"), APMRockCharacter::StaticClass());
    A.Link(Exec, A.Pin(A.Result(true), UEdGraphSchema_K2::PN_Execute));

    Exec = U.Guard(U.Pin(Update, UEdGraphSchema_K2::PN_Then), U.Get(TEXT("RangeActive")), Inactive); Exec = U.BotReady(U.Current(Exec, Retire), Retire);
    Exec = U.Guard(Exec, U.Valid(U.Get(TEXT("RangeCore"))), Retire); Exec = U.Guard(Exec, U.Call(AActor::StaticClass(), TEXT("HasAuthority"), U.Get(TEXT("RangeCore")))->GetReturnValuePin(), Retire);
    Exec = U.Guard(Exec, U.Binary(TEXT("EqualEqual_ObjectObject"), U.Call(AActor::StaticClass(), TEXT("GetLevel"), U.Get(TEXT("RangeCore")))->GetReturnValuePin(), U.Call(AActor::StaticClass(), TEXT("GetLevel"), U.Self)->GetReturnValuePin()), Retire);
    Exec = U.Set(Exec, TEXT("RangeLastCoreLocation"), U.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), U.Get(TEXT("RangeCore")))->GetReturnValuePin()); Exec = U.Set(Exec, TEXT("RangeLastBotLocation"), U.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), U.Get(TEXT("ConfiguredBot")))->GetReturnValuePin());
    auto* CoreAxes = U.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); U.Link(U.Get(TEXT("RangeLastCoreLocation")), U.Pin(CoreAxes, TEXT("InVec")));
    auto* BotAxes = U.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); U.Link(U.Get(TEXT("RangeLastBotLocation")), U.Pin(BotAxes, TEXT("InVec")));
    auto* FlatCore = U.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector")); U.Link(U.Pin(CoreAxes, TEXT("X")), U.Pin(FlatCore, TEXT("X"))); U.Link(U.Pin(CoreAxes, TEXT("Y")), U.Pin(FlatCore, TEXT("Y"))); U.Link(U.Pin(BotAxes, TEXT("Z")), U.Pin(FlatCore, TEXT("Z")));
    auto* Direction = U.Call(UKismetMathLibrary::StaticClass(), TEXT("GetDirectionUnitVector")); U.Link(U.Get(TEXT("RangeLastBotLocation")), U.Pin(Direction, TEXT("From"))); U.Link(FlatCore->GetReturnValuePin(), U.Pin(Direction, TEXT("To"))); Exec = U.Set(Exec, TEXT("RangeAimDirection"), Direction->GetReturnValuePin());
    // Deterministic zero-distance fallback. No mutation of bot facing/ability.
    auto* DirSize = U.Call(UKismetMathLibrary::StaticClass(), TEXT("VSizeSquared")); U.Link(U.Get(TEXT("RangeAimDirection")), U.Pin(DirSize, TEXT("A")));
    auto* DirBranch = U.Node<UK2Node_IfThenElse>(); U.Link(Exec, DirBranch->GetExecPin()); U.Link(U.Binary(TEXT("Greater_DoubleDouble"), DirSize->GetReturnValuePin(), nullptr, TEXT("0.000001")), DirBranch->GetConditionPin());
    auto* Velocity = U.Binary(TEXT("Subtract_VectorVector"), U.Call(AActor::StaticClass(), TEXT("GetVelocity"), U.Get(TEXT("RangeCore")))->GetReturnValuePin(), U.Call(AActor::StaticClass(), TEXT("GetVelocity"), U.Get(TEXT("ConfiguredBot")))->GetReturnValuePin());
    auto* SetVel = U.Set(nullptr, TEXT("RangeLastVelocity"), Velocity); auto* SetVelIn = SetVel->GetOwningNode()->FindPin(UEdGraphSchema_K2::PN_Execute); U.Link(DirBranch->GetThenPin(), SetVelIn);
    U.Link(U.Set(DirBranch->GetElsePin(), TEXT("RangeAimDirection"), U.Call(AActor::StaticClass(), TEXT("GetActorForwardVector"), U.Get(TEXT("ConfiguredBot")))->GetReturnValuePin()), SetVelIn); Exec = SetVel;
    Exec = U.Set(Exec, TEXT("RangeForecastLocation"), U.Binary(TEXT("Add_VectorVector"), U.Get(TEXT("RangeLastCoreLocation")), U.Binary(TEXT("Multiply_VectorFloat"), U.Get(TEXT("RangeLastVelocity")), U.Get(TEXT("RangeLeadSeconds")))));
    auto Sample = [&U](UEdGraphPin* CurrentExec, const TCHAR* Position, const TCHAR* Output)
    { auto* N = U.Call(U.BP->SkeletonGeneratedClass, TEXT("OSPlus_RangeContains"), U.Self); U.Link(U.Get(Position), U.Pin(N, TEXT("Position"))); U.Link(U.Get(TEXT("RangeLastBotLocation")), U.Pin(N, TEXT("Origin"))); U.Link(U.Get(TEXT("RangeAimDirection")), U.Pin(N, TEXT("Direction"))); return U.Set(U.Chain(CurrentExec, N), Output, N->GetReturnValuePin()); };
    Exec = Sample(Exec, TEXT("RangeLastCoreLocation"), TEXT("RangeSampleInside")); Exec = Sample(Exec, TEXT("RangeForecastLocation"), TEXT("RangeSampleWarning"));
    Exec = U.Set(Exec, TEXT("RangeSampleWarning"), U.Binary(TEXT("BooleanAND"), U.Get(TEXT("RangeSampleInside")), U.Binary(TEXT("BooleanAND"), U.Not(U.Get(TEXT("RangeSampleWarning"))), U.Binary(TEXT("Greater_DoubleDouble"), U.Get(TEXT("RangeLeadSeconds")), nullptr, TEXT("0")))));
    auto* BaseBranch = U.Node<UK2Node_IfThenElse>(); U.Link(Exec, BaseBranch->GetExecPin()); U.Link(U.Pin(Update, TEXT("Baseline")), BaseBranch->GetConditionPin());
    auto* BaseExec = U.Set(BaseBranch->GetThenPin(), TEXT("RangeInside"), U.Get(TEXT("RangeSampleInside"))); BaseExec = U.Set(BaseExec, TEXT("RangeWarning"), nullptr, TEXT("false"));
    // A baseline inside grants an occupancy episode without fabricating entry.
    auto* BaseInside = U.Node<UK2Node_IfThenElse>(); U.Link(BaseExec, BaseInside->GetExecPin()); U.Link(U.Get(TEXT("RangeInside")), BaseInside->GetConditionPin());
    U.Link(U.Set(BaseInside->GetThenPin(), TEXT("RangeEpisode"), nullptr, TEXT("1")), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute)); U.Link(BaseInside->GetElsePin(), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute));
    auto* Changed = U.Node<UK2Node_IfThenElse>(); U.Link(BaseBranch->GetElsePin(), Changed->GetExecPin()); U.Link(U.Binary(TEXT("NotEqual_BoolBool"), U.Get(TEXT("RangeInside")), U.Get(TEXT("RangeSampleInside"))), Changed->GetConditionPin());
    auto* ChangeExec = U.Set(Changed->GetThenPin(), TEXT("RangeInside"), U.Get(TEXT("RangeSampleInside"))); ChangeExec = U.Set(ChangeExec, TEXT("RangeWarning"), nullptr, TEXT("false")); ChangeExec = U.Set(ChangeExec, TEXT("RangeRevision"), U.Binary(TEXT("Add_IntInt"), U.Get(TEXT("RangeRevision")), nullptr, TEXT("1")));
    auto* Entered = U.Node<UK2Node_IfThenElse>(); U.Link(ChangeExec, Entered->GetExecPin()); U.Link(U.Get(TEXT("RangeInside")), Entered->GetConditionPin());
    auto* EnterExec = U.Set(Entered->GetThenPin(), TEXT("RangeEpisode"), U.Binary(TEXT("Add_IntInt"), U.Get(TEXT("RangeEpisode")), nullptr, TEXT("1")));
    U.Link(RangeEmit(U, EnterExec, 1), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute)); U.Link(RangeEmit(U, Entered->GetElsePin(), 3), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute));
    auto* ForecastChanged = U.Node<UK2Node_IfThenElse>(); U.Link(Changed->GetElsePin(), ForecastChanged->GetExecPin()); U.Link(U.Binary(TEXT("NotEqual_BoolBool"), U.Get(TEXT("RangeWarning")), U.Get(TEXT("RangeSampleWarning"))), ForecastChanged->GetConditionPin());
    U.Link(ForecastChanged->GetElsePin(), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute));
    auto* ForecastExec = U.Set(ForecastChanged->GetThenPin(), TEXT("RangeWarning"), U.Get(TEXT("RangeSampleWarning"))); ForecastExec = U.Set(ForecastExec, TEXT("RangeRevision"), U.Binary(TEXT("Add_IntInt"), U.Get(TEXT("RangeRevision")), nullptr, TEXT("1")));
    auto* Warning = U.Node<UK2Node_IfThenElse>(); U.Link(ForecastExec, Warning->GetExecPin()); U.Link(U.Get(TEXT("RangeWarning")), Warning->GetConditionPin());
    U.Link(RangeEmit(U, Warning->GetThenPin(), 2), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute)); U.Link(RangeEmit(U, Warning->GetElsePin(), 4), U.Pin(U.Result(true), UEdGraphSchema_K2::PN_Execute));
    // Rewire every invalid scope branch to retirement cleanup before its result.
    auto* RetireIn = U.Pin(Retire, UEdGraphSchema_K2::PN_Execute); auto RetireEdges = RetireIn->LinkedTo; RetireIn->BreakAllPinLinks();
    auto* StopCall = U.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopRange"), U.Self);
    for (auto* In : RetireEdges) U.Link(In, StopCall->GetExecPin());
    auto* Retired = U.Set(StopCall->GetThenPin(), TEXT("RangeRevision"), U.Binary(TEXT("Add_IntInt"), U.Get(TEXT("RangeRevision")), nullptr, TEXT("1"))); U.Link(RangeEmit(U, Retired, 4), RetireIn);

    Builder E{BP, RangeEvents}; E.MakeSelf();
    for (const auto& Pair : TArray<TPair<UK2Node_CustomEvent*, const TCHAR*>>{{CoreMoved, TEXT("RangeCoreMovementCount")}, {BotMoved, TEXT("RangeBotMovementCount")}})
    { auto* Active = E.Guard(E.Pin(Pair.Key, UEdGraphSchema_K2::PN_Then), E.Get(TEXT("RangeActive"))); auto* Counted = E.Set(Active, Pair.Value, E.Binary(TEXT("Add_IntInt"), E.Get(Pair.Value), nullptr, TEXT("1"))); auto* N = E.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_RangeUpdate"), E.Self); E.Literal(N, TEXT("Baseline"), TEXT("false")); E.Chain(Counted, N); }
    // The real Core notification invalidates even redirects whose old/new
    // velocities both forecast an exit. No FHitData is forwarded into Lua.
    Exec = E.Guard(E.Pin(Redirected, UEdGraphSchema_K2::PN_Then), E.Get(TEXT("RangeActive")));
    Exec = E.Guard(Exec, E.Binary(TEXT("EqualEqual_ObjectObject"), E.Pin(Redirected,TEXT("Core")), E.Get(TEXT("RangeCore"))));
    Exec = E.Set(Exec,TEXT("RangeWarning"),nullptr,TEXT("false")); Exec = E.Set(Exec,TEXT("RangeRevision"),E.Binary(TEXT("Add_IntInt"),E.Get(TEXT("RangeRevision")),nullptr,TEXT("1"))); RangeEmit(E,Exec,4);
    Exec = E.Set(E.Pin(EdgeEvent, UEdGraphSchema_K2::PN_Then), TEXT("LastRangeEdge"), E.Pin(EdgeEvent, TEXT("Edge"))); Exec = E.Set(Exec, TEXT("LastRangeEpisode"), E.Pin(EdgeEvent, TEXT("Episode"))); Exec = E.Set(Exec, TEXT("LastRangeRevision"), E.Pin(EdgeEvent, TEXT("Revision"))); E.Set(Exec, TEXT("RangeEventCount"), E.Binary(TEXT("Add_IntInt"), E.Get(TEXT("RangeEventCount")), nullptr, TEXT("1")));
    for (auto* B : {&C, &S, &A, &U, &E}) if (!B->OK) return B->Error;
    return FString();
}
