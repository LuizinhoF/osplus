// Completion controls extend the accepted desktop picker. The stock cooked
// widget owns interaction; Lua publishes scalar snapshots and validates intents.
#include "Components/ComboBoxString.h"
#include "Components/SizeBoxSlot.h"
#include "Components/WrapBoxSlot.h"
namespace PracticeUI {
constexpr int32 SetupRows=12;
UEdGraphPin* CompletionInt(Graph& G,UEdGraphPin* V,int32 I) {
 auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt")); G.Link(V,G.Pin(C,TEXT("A"))); G.Lit(C,TEXT("B"),*FString::FromInt(I));return C->GetReturnValuePin();
}
UEdGraphPin* CompletionString(Graph& G,UEdGraphPin* V) {
 auto* C=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Conv_IntToString"));G.Link(V,G.Pin(C,TEXT("InInt")));return C->GetReturnValuePin();
}
bool CompletionTree(UWidgetBlueprint* P,FString& Errors) {
 auto* Tree=P->WidgetTree.Get();auto* Body=Cast<UVerticalBox>(Tree->FindWidget(TEXT("PopoverBody")));
 if(!Body) {Errors+=TEXT("picker body missing; ");return false;}
 auto* Hint=Cast<UTextBlock>(Tree->FindWidget(TEXT("CloseHint")));
 if(!Hint) {Errors+=TEXT("close hint missing; ");return false;}
 Hint->SetText(FText::FromString(TEXT("ESC  Close")));
 if(Tree->FindWidget(TEXT("SetupPanel"))) return true;
 auto* Panel=Widget<UVerticalBox>(Tree,TEXT("SetupPanel"));Panel->SetVisibility(ESlateVisibility::Collapsed);
 Body->InsertChildAt(Body->GetChildIndex(Tree->FindWidget(TEXT("StatusSize"))),Panel);
 auto* Help=Label(Tree,TEXT("SetupHelp"),TEXT("Choose a level for each player. The host controls bots and the arena."),12);
 Help->SetAutoWrapText(true);Help->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Panel->AddChildToVerticalBox(Help)->SetPadding(FMargin(0,4,0,10));
 auto* Limit=Widget<USizeBox>(Tree,TEXT("SetupListSize"));Limit->SetMaxDesiredHeight(260);Panel->AddChildToVerticalBox(Limit);
 auto* Scroll=Widget<UScrollBox>(Tree,TEXT("SetupList"));Limit->AddChild(Scroll);
 for(int I=0;I<SetupRows;++I) {
  auto* Row=Widget<UHorizontalBox>(Tree,*QN(TEXT("SetupRow"),I));Row->SetVisibility(ESlateVisibility::Collapsed);Scroll->AddChild(Row);
  auto* Column=Widget<UVerticalBox>(Tree,*QN(TEXT("SetupNameColumn"),I));auto* S=Row->AddChildToHorizontalBox(Column);S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetVerticalAlignment(VAlign_Center);S->SetPadding(FMargin(0,5,8,5));
  Column->AddChildToVerticalBox(Label(Tree,*QN(TEXT("SetupName"),I),TEXT(""),14));
  auto* Detail=Label(Tree,*QN(TEXT("SetupDetail"),I),TEXT(""),11);Detail->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));Column->AddChildToVerticalBox(Detail);
  auto* LevelSize=Widget<USizeBox>(Tree,*QN(TEXT("SetupLevelSize"),I));LevelSize->SetWidthOverride(62);auto* LS=Row->AddChildToHorizontalBox(LevelSize);LS->SetVerticalAlignment(VAlign_Center);LS->SetPadding(FMargin(4));
  auto* Level=Widget<UComboBoxString>(Tree,*QN(TEXT("SetupLevel"),I));Level->Font=Font(14);Level->ContentPadding=FMargin(8,6);Level->MaxListHeight=240;Level->EnableGamepadNavigationMode=true;
  Level->WidgetStyle.ComboButtonStyle.ButtonStyle=DesktopButtonStyle();Level->ForegroundColor=FSlateColor(FLinearColor(.83f,.91f,.94f));LevelSize->AddChild(Level);
  auto* Change=Button(Tree,*QN(TEXT("SetupCharacter"),I),TEXT("CHANGE"),10);Change->SetStyle(DesktopButtonStyle());auto* CS=Row->AddChildToHorizontalBox(Change);CS->SetVerticalAlignment(VAlign_Center);CS->SetPadding(FMargin(4,0,0,0));
 }
 auto* Actions=Widget<UHorizontalBox>(Tree,TEXT("SetupActions"));Panel->AddChildToVerticalBox(Actions)->SetPadding(FMargin(0,14,0,6));
 auto* Arena=Widget<UHorizontalBox>(Tree,TEXT("SetupArena"));Panel->AddChildToVerticalBox(Arena)->SetPadding(FMargin(0,2,0,10));
 const TCHAR* Names[]={TEXT("SetupCooldowns"),TEXT("SetupEnergy"),TEXT("SetupOvertime"),TEXT("SetupCore")};
 const TCHAR* Labels[]={TEXT("RESET MY COOLDOWNS"),TEXT("FILL MY ENERGY"),TEXT("OVERTIME: OFF"),TEXT("RESPAWN CORE")};
 for(int I=0;I<4;++I) {auto* B=Button(Tree,Names[I],Labels[I],11);B->SetStyle(DesktopButtonStyle());auto* S=(I<2?Actions:Arena)->AddChildToHorizontalBox(B);S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetPadding(FMargin(I%2?4:0,0,I%2?0:4,0));}
 auto* Bindings=Label(Tree,TEXT("SetupBindingsHint"),TEXT("Customize Practice shortcuts in Esc > Controls."),11);Bindings->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));Panel->AddChildToVerticalBox(Bindings);
 return true;
}
bool CompletionFooter(UWidgetBlueprint* P,FString& Errors) {
 // Upgrade the saved language graph in place; native key bindings are now
 // customizable, so its compact footer must not advertise a fixed chord.
 auto* Fn=FindGraph(P,TEXT("OSPlus_SetOptionsLanguage"));int32 Found=0;
 if(Fn)for(const auto& Node:Fn->Nodes)if(auto* Call=Cast<UK2Node_CallFunction>(Node.Get())) {
  if(Call->FunctionReference.GetMemberName()!=TEXT("SelectString"))continue;
  auto* Pt=Call->FindPin(TEXT("A"));auto* En=Call->FindPin(TEXT("B"));if(!Pt||!En)continue;
  const bool Portuguese=Pt->DefaultValue==TEXT("ESC  Fechar     ·     CTRL + F10  Trocar de time")||Pt->DefaultValue==TEXT("ESC  Fechar");
  const bool English=En->DefaultValue==TEXT("ESC  Close     ·     CTRL + F10  Switch team")||En->DefaultValue==TEXT("ESC  Close");
  if(Portuguese&&English){Pt->DefaultValue=TEXT("ESC  Fechar");En->DefaultValue=TEXT("ESC  Close");++Found;}
 }
 if(Found!=1){Errors+=TEXT("close hint language seam missing or ambiguous; ");return false;}
 return true;
}
bool CompletionSteppers(UWidgetBlueprint* P,FString& Errors,bool& BindSteps) {
 BindSteps=P->WidgetTree->FindWidget(TEXT("SetupLevelText0"))==nullptr;if(!BindSteps)return true;
 // ComboBoxString caches its read-only font when Slate is built. Replace it
 // with ordinary native-font TextBlocks and buttons, with the same intent API.
 for(int I=0;I<SetupRows;++I) {
  const FName OldName(*QN(TEXT("SetupLevel"),I));auto* Old=P->WidgetTree->FindWidget(OldName);auto* Size=Cast<USizeBox>(P->WidgetTree->FindWidget(*QN(TEXT("SetupLevelSize"),I)));
  if(!Old||!Size){Errors+=TEXT("old level control missing; ");return false;}
  for(const auto& EventGraph:P->UbergraphPages){const auto Nodes=EventGraph->Nodes;for(const auto& Node:Nodes)if(auto* Event=Cast<UK2Node_ComponentBoundEvent>(Node.Get()))if(Event->ComponentPropertyName==OldName)FBlueprintEditorUtils::RemoveNode(P,Event,true);}
  P->WidgetTree->RemoveWidget(Old);Old->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
  Size->SetWidthOverride(130);Size->SetHeightOverride(40);auto* Row=Widget<UHorizontalBox>(P->WidgetTree,*QN(TEXT("SetupLevelStepper"),I));Size->AddChild(Row);
  auto* Minus=Button(P->WidgetTree,*QN(TEXT("SetupLevelMinus"),I),TEXT("-"),18);Minus->SetStyle(DesktopButtonStyle());auto* M=Row->AddChildToHorizontalBox(Minus);M->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
  auto* NumberSize=Widget<USizeBox>(P->WidgetTree,*QN(TEXT("SetupLevelNumberSize"),I));NumberSize->SetWidthOverride(42);Row->AddChild(NumberSize);
  auto* Number=Label(P->WidgetTree,*QN(TEXT("SetupLevelText"),I),TEXT("0"),16);Number->SetJustification(ETextJustify::Center);NumberSize->AddChild(Number);if(auto* Slot=Cast<USizeBoxSlot>(Number->Slot))Slot->SetVerticalAlignment(VAlign_Center);
  auto* Plus=Button(P->WidgetTree,*QN(TEXT("SetupLevelPlus"),I),TEXT("+"),18);Plus->SetStyle(DesktopButtonStyle());Row->AddChildToHorizontalBox(Plus)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
  for(const TCHAR* N:{TEXT("SetupLevelValue"),TEXT("SetupLevelMinimum"),TEXT("SetupLevelMaximum")})State(P,*QN(N,I),Int());
 }
 return true;
}
bool CompletionFunctions(UWidgetBlueprint* P,UWidgetBlueprint* T,FString& Errors,bool BindEvents,bool BindSteps) {
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_ClearSetupIntent")));auto* E=G.Set(G.Start(),TEXT("SetupPendingAction"),nullptr,TEXT("0"));E=G.Set(E,TEXT("SetupPendingToken"),nullptr,TEXT(""));G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetupFonts")));auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("BodyFont"))));
  for(const TCHAR* N:{TEXT("SetupHelp"),TEXT("SetupBindingsHint"),TEXT("SetupCooldownsLabel"),TEXT("SetupEnergyLabel"),TEXT("SetupCoreLabel"),TEXT("SetupOvertimeLabel")})E=FontForText(G,E,N,G.Get(TEXT("BodyFont")));
  for(int I=0;I<SetupRows;++I) {
   for(const auto& N:{QN(TEXT("SetupName"),I),QN(TEXT("SetupDetail"),I),QN(TEXT("SetupCharacter"),I)+TEXT("Label"),QN(TEXT("SetupLevelText"),I),QN(TEXT("SetupLevelMinus"),I)+TEXT("Label"),QN(TEXT("SetupLevelPlus"),I)+TEXT("Label")})E=FontForText(G,E,*N,G.Get(TEXT("BodyFont")));
  }
  G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetSetupState")));auto* E=G.Start();
  for(const TCHAR* N:{TEXT("SetupAllowed"),TEXT("SetupShared"),TEXT("SetupOvertimeActive")}) E=G.Set(E,N,G.In(N));
  G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSetup"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetSetupRow")));auto* E=G.Start();
  for(int I=0;I<SetupRows;++I) {
   auto* B=G.Branch(E,CompletionInt(G,G.In(TEXT("Index")),I));auto* Row=B->GetThenPin();
   Row=G.Set(Row,*QN(TEXT("SetupToken"),I),G.In(TEXT("Token")));Row=G.Set(Row,*QN(TEXT("SetupEditable"),I),G.In(TEXT("Editable")));Row=G.Set(Row,*QN(TEXT("SetupBot"),I),G.In(TEXT("Bot")));
   Row=G.SetText(Row,*QN(TEXT("SetupName"),I),G.FromString(G.In(TEXT("Name"))));Row=G.SetText(Row,*QN(TEXT("SetupDetail"),I),G.FromString(G.In(TEXT("Detail"))));
   auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));G.Link(G.In(TEXT("Token")),G.Pin(Empty,TEXT("InString")));
   Row=DesktopVisibility(G,Row,*QN(TEXT("SetupRow"),I),G.Unary(TEXT("Not_PreBool"),Empty->GetReturnValuePin()));
   Row=DesktopVisibility(G,Row,*QN(TEXT("SetupCharacter"),I),G.In(TEXT("Bot")));
   Row=G.Set(Row,*QN(TEXT("SetupLevelValue"),I),G.In(TEXT("Level")));Row=G.SetText(Row,*QN(TEXT("SetupLevelText"),I),G.FromString(CompletionString(G,G.In(TEXT("Level")))));
   Row=G.Set(Row,*QN(TEXT("SetupLevelMinimum"),I),nullptr,TEXT("2147483647"));Row=G.Set(Row,*QN(TEXT("SetupLevelMaximum"),I),nullptr,TEXT("-2147483648"));
   auto* Options=G.Call(UKismetStringLibrary::StaticClass(),TEXT("ParseIntoArray"));G.Link(G.In(TEXT("LevelOptions")),G.Pin(Options,TEXT("SourceString")));G.Lit(Options,TEXT("Delimiter"),TEXT("|"));G.Lit(Options,TEXT("CullEmptyStrings"),TEXT("true"));
   auto* Loop=G.ForEach(Row,Options->GetReturnValuePin());if(!Loop)return false;
   auto* Value=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Conv_StringToInt"));G.Link(G.Pin(Loop,TEXT("Array Element")),G.Pin(Value,TEXT("InString")));
   auto* Each=G.Set(G.Pin(Loop,TEXT("LoopBody")),*QN(TEXT("SetupLevelMinimum"),I),G.Binary(TEXT("Min"),G.Get(*QN(TEXT("SetupLevelMinimum"),I)),Value->GetReturnValuePin()));G.Set(Each,*QN(TEXT("SetupLevelMaximum"),I),G.Binary(TEXT("Max"),G.Get(*QN(TEXT("SetupLevelMaximum"),I)),Value->GetReturnValuePin()));Row=G.Pin(Loop,TEXT("Completed"));
   G.End(G.Chain(Row,G.Own(TEXT("OSPlus_RefreshSetup"))));E=B->GetElsePin();
  }
  G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetupRequest")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),3));E=G.Guard(E,G.Get(TEXT("CanOpen")));E=G.Guard(E,G.Get(TEXT("SetupAllowed")));
  auto* Shared=G.Binary(TEXT("BooleanOR"),CompletionInt(G,G.In(TEXT("Action")),4),G.Binary(TEXT("BooleanOR"),CompletionInt(G,G.In(TEXT("Action")),5),CompletionInt(G,G.In(TEXT("Action")),6)));
  E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Shared),G.Get(TEXT("SetupShared"))));
  E=G.Guard(E,CompletionInt(G,G.Get(TEXT("SetupPendingAction")),0));
  E=G.Set(E,TEXT("SetupPendingRevision"),G.Get(TEXT("SessionRevision")));E=G.Set(E,TEXT("SetupPendingAction"),G.In(TEXT("Action")));E=G.Set(E,TEXT("SetupPendingToken"),G.In(TEXT("Token")));E=G.Set(E,TEXT("SetupPendingValue"),G.In(TEXT("Value")));
  G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSetup"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_RefreshSetup")));auto* E=G.Start();auto* Page=G.IsKind(G.Get(TEXT("ActiveKind")),3);
  E=G.Visible(E,G.Get(TEXT("ShortcutsText")),TEXT("Collapsed"));E=DesktopVisibility(G,E,TEXT("SetupPanel"),Page);
  E=G.SetText(E,TEXT("ShortcutsButtonLabel"),QueueLocalized(G,TEXT("SETUP"),TEXT("AJUSTES")));
  E=G.SetText(E,TEXT("SetupHelp"),QueueLocalized(G,TEXT("Choose a level for each player. The host controls bots and the arena."),TEXT("Escolha o nível de cada jogador. O líder controla bots e a arena.")));
  E=G.SetText(E,TEXT("SetupCooldownsLabel"),QueueLocalized(G,TEXT("RESET MY COOLDOWNS"),TEXT("REINICIAR RECARGAS")));
  E=G.SetText(E,TEXT("SetupEnergyLabel"),QueueLocalized(G,TEXT("FILL MY ENERGY"),TEXT("ENCHER MINHA ENERGIA")));
  E=G.SetText(E,TEXT("SetupCoreLabel"),QueueLocalized(G,TEXT("RESPAWN CORE"),TEXT("RECRIAR NÚCLEO")));
  E=G.SetText(E,TEXT("SetupBindingsHint"),QueueLocalized(G,TEXT("Customize Practice shortcuts in Esc > Controls."),TEXT("Personalize os atalhos de treino em Esc > Controles.")));
  auto* OT=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Link(G.ToString(QueueLocalized(G,TEXT("OVERTIME: ON"),TEXT("PRORROGAÇÃO: SIM"))),G.Pin(OT,TEXT("A")));G.Link(G.ToString(QueueLocalized(G,TEXT("OVERTIME: OFF"),TEXT("PRORROGAÇÃO: NÃO"))),G.Pin(OT,TEXT("B")));G.Link(G.Get(TEXT("SetupOvertimeActive")),G.Pin(OT,TEXT("bPickA")));E=G.SetText(E,TEXT("SetupOvertimeLabel"),G.FromString(OT->GetReturnValuePin()));
  auto* Allowed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SetupAllowed")),CompletionInt(G,G.Get(TEXT("SetupPendingAction")),0)));
  E=G.Enabled(E,G.Get(TEXT("SetupCooldowns")),Allowed);E=G.Enabled(E,G.Get(TEXT("SetupEnergy")),Allowed);
  E=DesktopVisibility(G,E,TEXT("SetupArena"),G.Get(TEXT("SetupShared")));auto* Shared=G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("SetupShared")));
  E=G.Enabled(E,G.Get(TEXT("SetupOvertime")),Shared);E=G.Enabled(E,G.Get(TEXT("SetupCore")),Shared);E=DesktopStyleBranch(G,E,TEXT("SetupOvertime"),G.Get(TEXT("SetupOvertimeActive")));
  for(int I=0;I<SetupRows;++I) {auto* CanEdit=G.Binary(TEXT("BooleanAND"),Allowed,G.Get(*QN(TEXT("SetupEditable"),I)));E=G.Enabled(E,G.Get(*QN(TEXT("SetupLevelMinus"),I)),G.Binary(TEXT("BooleanAND"),CanEdit,G.Binary(TEXT("Greater_IntInt"),G.Get(*QN(TEXT("SetupLevelValue"),I)),G.Get(*QN(TEXT("SetupLevelMinimum"),I)))));E=G.Enabled(E,G.Get(*QN(TEXT("SetupLevelPlus"),I)),G.Binary(TEXT("BooleanAND"),CanEdit,G.Binary(TEXT("Less_IntInt"),G.Get(*QN(TEXT("SetupLevelValue"),I)),G.Get(*QN(TEXT("SetupLevelMaximum"),I)))));E=G.Enabled(E,G.Get(*QN(TEXT("SetupCharacter"),I)),G.Binary(TEXT("BooleanAND"),Shared,G.Get(*QN(TEXT("SetupBot"),I))));E=G.SetText(E,*(QN(TEXT("SetupCharacter"),I)+TEXT("Label")),QueueLocalized(G,TEXT("CHANGE"),TEXT("TROCAR")));}
  // The full awakening catalog has the same native search flow as characters.
  E=TileDimension(G,E,TEXT("InspectionSize"),TEXT("SetHeightOverride"),140,38,G.IsKind(G.Get(TEXT("ActiveKind")),2));
  auto* Awake=G.Branch(E,G.IsKind(G.Get(TEXT("ActiveKind")),2));
  auto* SearchE=G.Visible(Awake->GetThenPin(),G.Get(TEXT("Search")),TEXT("Visible"));
  SearchE=G.Visible(SearchE,G.Get(TEXT("InspectionSize")),TEXT("HitTestInvisible"));
  for(const TCHAR* F:{TEXT("SetMinDesiredHeight"),TEXT("SetMaxDesiredHeight")}) {auto* Size=G.Call(USizeBox::StaticClass(),F,G.Get(TEXT("GridMaximum")));G.Lit(Size,FString(F)==TEXT("SetMinDesiredHeight")?TEXT("InMinDesiredHeight"):TEXT("InMaxDesiredHeight"),FString(F)==TEXT("SetMinDesiredHeight")?TEXT("330"):TEXT("370"));SearchE=G.Chain(SearchE,Size);}
  auto* Hint=G.Call(UEditableTextBox::StaticClass(),TEXT("SetHintText"),G.Get(TEXT("Search")));G.Link(QueueLocalized(G,TEXT("Search awakenings"),TEXT("Buscar despertares")),G.Pin(Hint,TEXT("InText")));SearchE=G.Chain(SearchE,Hint);
  SearchE=G.Set(SearchE,TEXT("VisibleItemCount"),nullptr,TEXT("0"));auto* Loop=G.ForEach(SearchE,G.Children(TEXT("Awakenings")));if(!Loop)return false;
  auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),T->GeneratedClass);auto* Apply=G.Call(T->GeneratedClass,TEXT("OSPlus_ApplyFilter"),Child);G.Lit(Apply,TEXT("OnlyEquipped"),TEXT("false"));G.Link(G.ToString(G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("Search")))->GetReturnValuePin()),G.Pin(Apply,TEXT("SearchText")));
  auto* Count=G.Branch(G.Chain(G.Pin(Loop,TEXT("LoopBody")),Apply),G.Binary(TEXT("BooleanAND"),G.IsKind(G.Get(TEXT("ItemKind"),T->GeneratedClass,Child),2),G.IsKind(G.Call(UWidget::StaticClass(),TEXT("GetVisibility"),Child)->GetReturnValuePin(),0)));
  auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(TEXT("VisibleItemCount")),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),TEXT("1"));G.Set(Count->GetThenPin(),TEXT("VisibleItemCount"),Add->GetReturnValuePin());
  SearchE=DesktopVisibility(G,G.Pin(Loop,TEXT("Completed")),TEXT("NoResults"),CompletionInt(G,G.Get(TEXT("VisibleItemCount")),0));
  auto* Join=G.Own(TEXT("OSPlus_ClearSetupRefreshJoin"));G.Link(SearchE,Join->GetExecPin());G.Link(Awake->GetElsePin(),Join->GetExecPin());E=Join->GetThenPin();
  // Title changes only on this page; other categories retain their native copy.
  auto* B=G.Branch(E,Page);G.End(B->GetElsePin());G.End(G.SetText(B->GetThenPin(),TEXT("Title"),QueueLocalized(G,TEXT("PRACTICE SETUP"),TEXT("AJUSTES DE TREINO"))));if(!Check(G,Errors))return false;
 }
 if(BindEvents) {
  Graph G(P,Events(P));
  for(int I=0;I<SetupRows;++I) {
   auto* Bot=Bound(G,*QN(TEXT("SetupCharacter"),I),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Bot,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("SetupShared")));auto* C=G.Own(TEXT("OSPlus_SetupRequest"));G.Lit(C,TEXT("Action"),TEXT("6"));G.Link(G.Get(*QN(TEXT("SetupToken"),I)),G.Pin(C,TEXT("Token")));G.Chain(E,C);
  }
  const TCHAR* Names[]={TEXT("SetupCooldowns"),TEXT("SetupEnergy"),TEXT("SetupCore"),TEXT("SetupOvertime")};
  for(int I=0;I<4;++I) {auto* B=Bound(G,Names[I],TEXT("OnClicked"));auto* E=G.Pin(B,UEdGraphSchema_K2::PN_Then);if(I>=2)E=G.Guard(E,G.Get(TEXT("SetupShared")));auto* C=G.Own(TEXT("OSPlus_SetupRequest"));G.Lit(C,TEXT("Action"),*FString::FromInt(I+2));if(I==3){auto* V=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Conv_BoolToInt"));G.Link(G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SetupOvertimeActive"))),G.Pin(V,TEXT("InBool")));G.Link(V->GetReturnValuePin(),G.Pin(C,TEXT("Value")));}G.Chain(E,C);}
  if(!Check(G,Errors))return false;
 }
 if(BindSteps){Graph G(P,Events(P));for(int I=0;I<SetupRows;++I)for(bool Plus:{false,true}) {
  auto* Click=Bound(G,*QN(Plus?TEXT("SetupLevelPlus"):TEXT("SetupLevelMinus"),I),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(*QN(TEXT("SetupEditable"),I)));
  E=G.Guard(E,G.Binary(Plus?TEXT("Less_IntInt"):TEXT("Greater_IntInt"),G.Get(*QN(TEXT("SetupLevelValue"),I)),G.Get(*QN(Plus?TEXT("SetupLevelMaximum"):TEXT("SetupLevelMinimum"),I))));
  auto* Value=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(*QN(TEXT("SetupLevelValue"),I)),G.Pin(Value,TEXT("A")));G.Lit(Value,TEXT("B"),Plus?TEXT("1"):TEXT("-1"));
  auto* Request=G.Own(TEXT("OSPlus_SetupRequest"));G.Lit(Request,TEXT("Action"),TEXT("1"));G.Link(G.Get(*QN(TEXT("SetupToken"),I)),G.Pin(Request,TEXT("Token")));G.Link(Value->GetReturnValuePin(),G.Pin(Request,TEXT("Value")));G.Chain(E,Request);
 }if(!Check(G,Errors))return false;}
 return QueueAppend(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshSetup"),Errors)
  &&QueueAppend(P,TEXT("OSPlus_RefreshQueuePage"),TEXT("OSPlus_RefreshSetup"),Errors)
  &&QueueAppend(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_SetupFonts"),Errors)
  &&QueueAppend(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearSetupIntent"),Errors);
}
bool CompletionCompactAwakenings(UWidgetBlueprint* T,FString& Errors) {
 // Retain the accepted map/character dimensions and presentation. Only kind2
 // changes from a two-column description card to three compact named icons.
 Graph G(T,DesktopReset(T,TEXT("OSPlus_UpdateTilePresentation")));auto* Kind=G.Get(TEXT("ItemKind"));
 auto* Map=G.IsKind(Kind,4);auto* Awake=G.IsKind(Kind,2);auto* E=G.Start();
 E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetWidthOverride"),190,74,Map);
 E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetHeightOverride"),144,106,Map);
 auto* B=G.Branch(E,Awake);auto* Width=G.Call(USizeBox::StaticClass(),TEXT("SetWidthOverride"),G.Get(TEXT("TileSize")));G.Lit(Width,TEXT("InWidthOverride"),TEXT("126"));
 auto* Height=G.Call(USizeBox::StaticClass(),TEXT("SetHeightOverride"),G.Get(TEXT("TileSize")));G.Lit(Height,TEXT("InHeightOverride"),TEXT("118"));
 auto* Next=G.Call(USizeBox::StaticClass(),TEXT("SetWidthOverride"),G.Get(TEXT("IconSize")));
 G.Link(G.Chain(G.Chain(B->GetThenPin(),Width),Height),Next->GetExecPin());G.Link(B->GetElsePin(),Next->GetExecPin());
 auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));G.Lit(Select,TEXT("A"),TEXT("180"));G.Lit(Select,TEXT("B"),TEXT("64"));G.Link(Map,G.Pin(Select,TEXT("bPickA")));G.Link(Select->GetReturnValuePin(),G.Pin(Next,TEXT("InWidthOverride")));E=Next->GetThenPin();
 E=TileDimension(G,E,TEXT("IconSize"),TEXT("SetHeightOverride"),92,64,Map);
 auto* Wrap=G.Call(UTextBlock::StaticClass(),TEXT("SetAutoWrapText"),G.Get(TEXT("MapName")));G.Link(Awake,G.Pin(Wrap,TEXT("InAutoTextWrap")));E=G.Chain(E,Wrap);
 E=G.SetText(E,TEXT("MapName"),G.Get(TEXT("DisplayName")));E=G.Visible(E,G.Get(TEXT("MapName")),TEXT("HitTestInvisible"));
 E=G.SetText(E,TEXT("TileDescription"),G.Get(TEXT("ItemDescription")));E=G.Visible(E,G.Get(TEXT("TileDescriptionSize")),TEXT("Collapsed"));
 auto* Style=G.Own(TEXT("OSPlus_SetEquipped"));G.Link(G.Get(TEXT("Equipped")),G.Pin(Style,TEXT("Value")));G.End(G.Chain(E,Style));
 return Check(G,Errors)&&Compile(T,Errors);
}
// Section headings are noninteractive instances of the existing tile class.
// They preserve the exact parent checks and update paths for ordinary tiles.
bool CompletionCatalogs(UWidgetBlueprint* P,UWidgetBlueprint* T,FString& Errors) {
 if(!CompletionCompactAwakenings(T,Errors))return false;
 // Catalog-only legacy variants share native data with their current sibling.
 // Publish their verified copy after AddAwakening, without changing native data.
 if(!FindGraph(P,TEXT("OSPlus_SetAwakeningDisplay")))Declare(P,TEXT("OSPlus_SetAwakeningDisplay"),{{TEXT("Id"),Name()},{TEXT("Label"),Str()},{TEXT("Description"),Str()}});
 else DesktopReset(P,TEXT("OSPlus_SetAwakeningDisplay"));
 if(!Compile(P,Errors))return false;
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetAwakeningDisplay")));auto* Loop=G.ForEach(G.Start(),G.Children(TEXT("Awakenings")));if(!Loop)return false;
  auto* Tile=G.CastTo(G.Pin(Loop,TEXT("Array Element")),T->GeneratedClass);auto* E=G.Branch(G.Pin(Loop,TEXT("LoopBody")),G.Valid(Tile))->GetThenPin();
  E=G.Branch(E,G.IsKind(G.Get(TEXT("ItemKind"),T->GeneratedClass,Tile),2))->GetThenPin();E=G.Branch(E,G.Binary(TEXT("EqualEqual_NameName"),G.Get(TEXT("ItemId"),T->GeneratedClass,Tile),G.In(TEXT("Id"))))->GetThenPin();
  E=G.Set(E,TEXT("DisplayName"),G.FromString(G.In(TEXT("Label"))),nullptr,T->GeneratedClass,Tile);E=G.Set(E,TEXT("ItemDescription"),G.FromString(G.In(TEXT("Description"))),nullptr,T->GeneratedClass,Tile);
  auto* Line=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr"));G.Link(G.In(TEXT("Label")),G.Pin(Line,TEXT("A")));G.Lit(Line,TEXT("B"),TEXT("\n"));
  auto* Description=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr"));G.Link(Line->GetReturnValuePin(),G.Pin(Description,TEXT("A")));G.Link(G.In(TEXT("Description")),G.Pin(Description,TEXT("B")));
  auto* Tooltip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("TileButton"),T->GeneratedClass,Tile));G.Link(G.FromString(Description->GetReturnValuePin()),G.Pin(Tooltip,TEXT("InToolTipText")));E=G.Chain(E,Tooltip);
  E=G.Chain(E,G.Call(T->GeneratedClass,TEXT("OSPlus_UpdateTilePresentation"),Tile));
  auto* Filter=G.Call(T->GeneratedClass,TEXT("OSPlus_ApplyFilter"),Tile);G.Lit(Filter,TEXT("OnlyEquipped"),TEXT("false"));G.Link(G.ToString(G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("Search")))->GetReturnValuePin()),G.Pin(Filter,TEXT("SearchText")));G.Chain(E,Filter);
  G.End(G.Pin(Loop,TEXT("Completed")));if(!Check(G,Errors))return false;
 }
 bool Existing=FindGraph(T,TEXT("OSPlus_SetHeading"))!=nullptr;
 if(!Existing) {
  Declare(T,TEXT("OSPlus_SetHeading"),{{TEXT("Label"),Str()},{TEXT("FontObject"),Obj(UObject::StaticClass())}});
  Declare(P,TEXT("OSPlus_AddCatalogHeading"),{{TEXT("Kind"),Byte()},{TEXT("Label"),Str()}});
 } else {DesktopReset(T,TEXT("OSPlus_SetHeading"));DesktopReset(P,TEXT("OSPlus_AddCatalogHeading"));}
 if(!Compile(T,Errors)||!Compile(P,Errors))return false;
 {
  Graph G(T,FindGraph(T,TEXT("OSPlus_SetHeading")));auto* E=G.Set(G.Start(),TEXT("ItemKind"),nullptr,TEXT("0"));E=G.Set(E,TEXT("DisplayName"),G.FromString(G.In(TEXT("Label"))));
  E=G.SetText(E,TEXT("MapName"),G.FromString(G.In(TEXT("Label"))));E=G.Visible(E,G.Get(TEXT("MapName")),TEXT("HitTestInvisible"));
  for(const TCHAR* N:{TEXT("IconSize"),TEXT("TileDescriptionSize"),TEXT("EquippedMark")})E=G.Visible(E,G.Get(N),TEXT("Collapsed"));
  auto* W=G.Call(USizeBox::StaticClass(),TEXT("SetWidthOverride"),G.Get(TEXT("TileSize")));G.Lit(W,TEXT("InWidthOverride"),TEXT("400"));E=G.Chain(E,W);
  auto* H=G.Call(USizeBox::StaticClass(),TEXT("SetHeightOverride"),G.Get(TEXT("TileSize")));G.Lit(H,TEXT("InHeightOverride"),TEXT("34"));E=G.Chain(E,H);
  E=G.Enabled(E,G.Get(TEXT("TileButton")),nullptr,false);E=FontForText(G,E,TEXT("MapName"),G.In(TEXT("FontObject")));G.End(E);if(!Check(G,Errors))return false;
 }
 if(!Compile(T,Errors))return false;
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_AddCatalogHeading")));auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("SessionPC"))));
  E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.IsKind(G.In(TEXT("Kind")),2),G.IsKind(G.In(TEXT("Kind")),4)));
  auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create"));G.Pin(Create,TEXT("WidgetType"))->DefaultObject=T->GeneratedClass;G.Link(G.Get(TEXT("SessionPC")),G.Pin(Create,TEXT("OwningPlayer")));E=G.Chain(E,Create);
  auto* Tile=G.CastTo(Create->GetReturnValuePin(),T->GeneratedClass);E=G.Guard(E,G.Valid(Tile));auto* Setup=G.Call(T->GeneratedClass,TEXT("OSPlus_SetHeading"),Tile);G.Link(G.In(TEXT("Label")),G.Pin(Setup,TEXT("Label")));G.Link(G.Get(TEXT("BodyFont")),G.Pin(Setup,TEXT("FontObject")));E=G.Chain(E,Setup);
  auto* B=G.Branch(E,G.IsKind(G.In(TEXT("Kind")),2));
  for(int I=0;I<2;++I) {auto* Add=G.Call(UWrapBox::StaticClass(),TEXT("AddChildToWrapBox"),G.Get(I==0?TEXT("Awakenings"):TEXT("Maps")));G.Link(Tile,G.Pin(Add,TEXT("Content")));auto* Next=G.Chain(I==0?B->GetThenPin():B->GetElsePin(),Add);auto* Fill=G.Call(UWrapBoxSlot::StaticClass(),TEXT("SetFillEmptySpace"),Add->GetReturnValuePin());G.Lit(Fill,TEXT("InbFillEmptySpace"),TEXT("true"));G.End(G.Chain(Next,Fill));}
  if(!Check(G,Errors))return false;
 }
 // Headers remain visible under filtering, but never count as matching items.
 if(!Existing) {
  auto* Start=EntryThen(T,TEXT("OSPlus_ApplyFilter"));if(!Start||Start->LinkedTo.Num()!=1)return false;auto* Next=Start->LinkedTo[0];Start->BreakLinkTo(Next);Graph G(T,FindGraph(T,TEXT("OSPlus_ApplyFilter")));auto* B=G.Branch(Start,G.IsKind(G.Get(TEXT("ItemKind")),0));G.End(G.Visible(B->GetThenPin(),G.Self,TEXT("HitTestInvisible")));G.Link(B->GetElsePin(),Next);if(!Check(G,Errors))return false;
 }
 return Compile(P,Errors)&&Compile(T,Errors)&&Save(T);
}
}
FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUICompletion() {
 using namespace PracticeUI;auto* P=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));auto* T=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));FString Errors;
 if(!P||!T||!FindGraph(P,TEXT("OSPlus_SetQueueState")))return TEXT("ERROR: accepted desktop/queue baseline missing");
 bool Existing=FindGraph(P,TEXT("OSPlus_SetSetupState"))!=nullptr,BindSteps=false;if(!CompletionTree(P,Errors)||!CompletionFooter(P,Errors)||!CompletionSteppers(P,Errors,BindSteps))return TEXT("ERROR: ")+Errors;
 if(!FindGraph(P,TEXT("OSPlus_ClearSetupRefreshJoin")))Declare(P,TEXT("OSPlus_ClearSetupRefreshJoin"),{});
 {Graph G(P,DesktopReset(P,TEXT("OSPlus_ClearSetupRefreshJoin")));G.End(G.Start());}
 if(!Existing) {
  for(const TCHAR* N:{TEXT("SetupAllowed"),TEXT("SetupShared"),TEXT("SetupOvertimeActive")})State(P,N,Bool());
  for(const TCHAR* N:{TEXT("SetupPendingRevision"),TEXT("SetupPendingAction"),TEXT("SetupPendingValue")})State(P,N,Int());State(P,TEXT("SetupPendingToken"),Str());
  for(int I=0;I<SetupRows;++I){State(P,*QN(TEXT("SetupToken"),I),Str());State(P,*QN(TEXT("SetupEditable"),I),Bool());State(P,*QN(TEXT("SetupBot"),I),Bool());}
  Declare(P,TEXT("OSPlus_SetSetupState"),{{TEXT("SetupAllowed"),Bool()},{TEXT("SetupShared"),Bool()},{TEXT("SetupOvertimeActive"),Bool()}});
  Declare(P,TEXT("OSPlus_SetSetupRow"),{{TEXT("Index"),Int()},{TEXT("Token"),Str()},{TEXT("Name"),Str()},{TEXT("Detail"),Str()},{TEXT("Level"),Int()},{TEXT("LevelOptions"),Str()},{TEXT("Editable"),Bool()},{TEXT("Bot"),Bool()}});
  Declare(P,TEXT("OSPlus_SetupRequest"),{{TEXT("Action"),Int()},{TEXT("Token"),Str()},{TEXT("Value"),Int()}});Declare(P,TEXT("OSPlus_RefreshSetup"),{});Declare(P,TEXT("OSPlus_SetupFonts"),{});Declare(P,TEXT("OSPlus_ClearSetupIntent"),{});
 }else for(const TCHAR* F:{TEXT("OSPlus_SetSetupState"),TEXT("OSPlus_SetSetupRow"),TEXT("OSPlus_SetupRequest"),TEXT("OSPlus_RefreshSetup"),TEXT("OSPlus_SetupFonts"),TEXT("OSPlus_ClearSetupIntent")})DesktopReset(P,F);
 if(!Compile(P,Errors)||!CompletionFunctions(P,T,Errors,!Existing,BindSteps)||!CompletionCatalogs(P,T,Errors)||!Compile(P,Errors)||!Save(P))return TEXT("ERROR: ")+Errors;
 return TEXT("PASS: Practice setup controls saved");
}
FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUICompletion() {
 using namespace PracticeUI;auto* P=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));if(!P||!EditorFree(P))return TEXT("ERROR: picker missing or editor imports");
 for(const TCHAR* F:{TEXT("OSPlus_SetSetupState"),TEXT("OSPlus_SetSetupRow"),TEXT("OSPlus_SetupRequest"),TEXT("OSPlus_RefreshSetup")})if(!FindGraph(P,F))return FString(TEXT("ERROR: missing "))+F;
 if(!P->WidgetTree->FindWidget(TEXT("SetupPanel")))return TEXT("ERROR: setup layout absent");
 auto* W=NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass);if(!W||!W->Initialize())return TEXT("ERROR: fixture widget initialization");
 FString Errors;int32 Passed=0;auto Check=[&](bool OK,const TCHAR* Message){if(OK)++Passed;else Errors+=FString(Message)+TEXT("; ");};
 auto B=[&](const TCHAR* N,bool V){FindFProperty<FBoolProperty>(P->GeneratedClass,N)->SetPropertyValue_InContainer(W,V);};
 auto I=[&](const TCHAR* N,int32 V){FindFProperty<FIntProperty>(P->GeneratedClass,N)->SetPropertyValue_InContainer(W,V);};
 auto Action=[&](){return FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupPendingAction"))->GetPropertyValue_InContainer(W);};
 auto Call=[&](const TCHAR* N){auto* F=W->FindFunction(N);FStructOnScope A(F);W->ProcessEvent(F,A.GetStructMemory());};
 auto* CloseHint=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("CloseHint")));if(!CloseHint)return TEXT("ERROR: close hint fixture missing");
 for(bool Portuguese:{false,true}){
  auto* F=W->FindFunction(TEXT("OSPlus_SetOptionsLanguage"));FStructOnScope A(F);FindFProperty<FBoolProperty>(F,TEXT("BrazilianPortuguese"))->SetPropertyValue_InContainer(A.GetStructMemory(),Portuguese);W->ProcessEvent(F,A.GetStructMemory());
  Check(CloseHint->GetText().ToString()==(Portuguese?TEXT("ESC  Fechar"):TEXT("ESC  Close")),Portuguese?TEXT("Portuguese footer has no fixed binding"):TEXT("English footer has no fixed binding"));
 }
 FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,3);B(TEXT("IsOpen"),true);B(TEXT("CanOpen"),true);B(TEXT("SetupAllowed"),true);B(TEXT("SetupShared"),false);Call(TEXT("OSPlus_RefreshSetup"));
 auto* Panel=Cast<UVerticalBox>(W->WidgetTree->FindWidget(TEXT("SetupPanel")));auto* Arena=W->WidgetTree->FindWidget(TEXT("SetupArena"));auto* Level=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("SetupLevelText0")));auto* Minus=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("SetupLevelMinus0")));auto* Plus=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("SetupLevelPlus0")));
 auto* Energy=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("SetupEnergy")));auto* Core=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("SetupCore")));auto* OT=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("SetupOvertime")));
 Check(Panel&&Arena&&Level&&Minus&&Plus&&Energy&&Core&&OT,TEXT("setup fixture widgets"));if(!Panel||!Arena||!Level||!Minus||!Plus||!Energy||!Core||!OT)return TEXT("ERROR: ")+Errors;
 Check(Panel->GetVisibility()==ESlateVisibility::Visible&&Arena->GetVisibility()==ESlateVisibility::Collapsed,TEXT("guest self controls visible, arena hidden"));
 Check(CloseHint->GetText().ToString()==TEXT("ESC  Fechar"),TEXT("page refresh preserves localized binding-neutral footer"));
 Core->OnClicked.Broadcast();OT->OnClicked.Broadcast();Check(Action()==0,TEXT("guest shared actions denied"));
 Energy->OnClicked.Broadcast();Check(Action()==3,TEXT("own energy action available to guest"));Call(TEXT("OSPlus_ClearSetupIntent"));
 {
  auto* F=W->FindFunction(TEXT("OSPlus_SetSetupRow"));FStructOnScope A(F);auto* V=A.GetStructMemory();
  for(const auto& Pair:TArray<TPair<FName,FString>>{{TEXT("Token"),TEXT("row:fixture")},{TEXT("Name"),TEXT("Player")},{TEXT("Detail"),TEXT("You · Juliette")},{TEXT("LevelOptions"),TEXT("1|2|3|4|5|6|7|8|9|10")}})FindFProperty<FStrProperty>(F,Pair.Key)->SetPropertyValue_InContainer(V,Pair.Value);
  FindFProperty<FIntProperty>(F,TEXT("Level"))->SetPropertyValue_InContainer(V,5);FindFProperty<FBoolProperty>(F,TEXT("Editable"))->SetPropertyValue_InContainer(V,true);W->ProcessEvent(F,V);
 }
 Check(Level->GetText().ToString()==TEXT("5")&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupLevelMinimum0"))->GetPropertyValue_InContainer(W)==1&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupLevelMaximum0"))->GetPropertyValue_InContainer(W)==10&&Action()==0,TEXT("native level publication displays value and derives bounds without intent"));
 Plus->OnClicked.Broadcast();Check(Action()==1&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupPendingValue"))->GetPropertyValue_InContainer(W)==6,TEXT("plus emits the next level"));
 Energy->OnClicked.Broadcast();Check(Action()==1,TEXT("pending intent is not overwritten"));Call(TEXT("OSPlus_ClearSetupIntent"));
 Minus->OnClicked.Broadcast();Check(Action()==1&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupPendingValue"))->GetPropertyValue_InContainer(W)==4,TEXT("minus emits the previous level"));Call(TEXT("OSPlus_ClearSetupIntent"));
 I(TEXT("SetupLevelValue0"),1);Call(TEXT("OSPlus_RefreshSetup"));Minus->OnClicked.Broadcast();Check(!Minus->GetIsEnabled()&&Plus->GetIsEnabled()&&Action()==0,TEXT("minimum disables and rejects decrement"));
 I(TEXT("SetupLevelValue0"),10);Call(TEXT("OSPlus_RefreshSetup"));Plus->OnClicked.Broadcast();Check(!Plus->GetIsEnabled()&&Minus->GetIsEnabled()&&Action()==0,TEXT("maximum disables and rejects increment"));
 B(TEXT("SetupEditable0"),false);Minus->OnClicked.Broadcast();Check(Action()==0,TEXT("noneditable player row rejects direct button event"));B(TEXT("SetupEditable0"),true);I(TEXT("SetupLevelValue0"),5);
 auto* NativeFont=NewObject<UFont>();FindFProperty<FObjectPropertyBase>(P->GeneratedClass,TEXT("BodyFont"))->SetObjectPropertyValue_InContainer(W,NativeFont);Call(TEXT("OSPlus_SetupFonts"));Check(Level->GetFont().FontObject==NativeFont&&CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("SetupLevelMinus0Label")))->GetFont().FontObject==NativeFont&&CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("SetupLevelPlus0Label")))->GetFont().FontObject==NativeFont,TEXT("level number and buttons receive native font"));
 Check(!W->WidgetTree->FindWidget(TEXT("SetupLevel0")),TEXT("no hidden fallback combo remains"));
 B(TEXT("SetupShared"),true);Call(TEXT("OSPlus_RefreshSetup"));OT->OnClicked.Broadcast();Check(Action()==5&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupPendingValue"))->GetPropertyValue_InContainer(W)==1,TEXT("host enables overtime explicitly"));Call(TEXT("OSPlus_ClearSetupIntent"));
 B(TEXT("SetupOvertimeActive"),true);OT->OnClicked.Broadcast();Check(Action()==5&&FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("SetupPendingValue"))->GetPropertyValue_InContainer(W)==0,TEXT("host disables overtime explicitly"));Call(TEXT("OSPlus_ClearSetupIntent"));
 B(TEXT("IsOpen"),false);Energy->OnClicked.Broadcast();Check(Action()==0,TEXT("closed setup rejects actions"));B(TEXT("IsOpen"),true);I(TEXT("SetupPendingAction"),4);Call(TEXT("OSPlus_Close"));Check(Action()==0,TEXT("closing cancels unconsumed setup intent"));
 {
  auto* T=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));auto* Display=W->FindFunction(TEXT("OSPlus_SetAwakeningDisplay"));auto* Awake=Cast<UWrapBox>(W->WidgetTree->FindWidget(TEXT("Awakenings")));
  if(!T||!Display||!Awake)return TEXT("ERROR: legacy display fixture API unavailable");
  TArray<UUserWidget*> Tiles;
  for(int N=0;N<3;++N){auto* Tile=NewObject<UUserWidget>(W,T->GeneratedClass);if(!Tile||!Tile->Initialize())return TEXT("ERROR: legacy tile fixture initialization");Tiles.Add(Tile);Awake->AddChild(Tile);
   FindFProperty<FByteProperty>(T->GeneratedClass,TEXT("ItemKind"))->SetPropertyValue_InContainer(Tile,N==2?0:2);
   FindFProperty<FNameProperty>(T->GeneratedClass,TEXT("ItemId"))->SetPropertyValue_InContainer(Tile,N==1?TEXT("current"):TEXT("legacy"));
   FindFProperty<FTextProperty>(T->GeneratedClass,TEXT("DisplayName"))->SetPropertyValue_InContainer(Tile,FText::FromString(TEXT("Original")));
   FindFProperty<FTextProperty>(T->GeneratedClass,TEXT("ItemDescription"))->SetPropertyValue_InContainer(Tile,FText::FromString(TEXT("Original description")));
   FindFProperty<FObjectPropertyBase>(T->GeneratedClass,TEXT("ParentPicker"))->SetObjectPropertyValue_InContainer(Tile,W);
  }
  // Deliberately put a nonmatching row before the target: loop misses must
  // continue rather than return early from the public picker function.
  Awake->RemoveChild(Tiles[0]);Awake->AddChild(Tiles[0]);
  FStructOnScope Args(Display);auto* V=Args.GetStructMemory();FindFProperty<FNameProperty>(Display,TEXT("Id"))->SetPropertyValue_InContainer(V,TEXT("legacy"));
  FindFProperty<FStrProperty>(Display,TEXT("Label"))->SetPropertyValue_InContainer(V,TEXT("Power Training (Legacy)"));FindFProperty<FStrProperty>(Display,TEXT("Description"))->SetPropertyValue_InContainer(V,TEXT("Verified legacy effect"));W->ProcessEvent(Display,V);
  auto* Tile=Tiles[0];auto* Title=Cast<UTextBlock>(Tile->WidgetTree->FindWidget(TEXT("MapName")));auto* Desc=Cast<UTextBlock>(Tile->WidgetTree->FindWidget(TEXT("TileDescription")));auto* Button=Cast<UButton>(Tile->WidgetTree->FindWidget(TEXT("TileButton")));
  Check(Title&&Desc&&Button&&Title->GetText().ToString()==TEXT("Power Training (Legacy)")&&Desc->GetText().ToString()==TEXT("Verified legacy effect"),TEXT("legacy label and stored description are published"));
  auto* TileSize=CastChecked<USizeBox>(Tile->WidgetTree->FindWidget(TEXT("TileSize")));auto* IconSize=CastChecked<USizeBox>(Tile->WidgetTree->FindWidget(TEXT("IconSize")));auto* DescSize=Tile->WidgetTree->FindWidget(TEXT("TileDescriptionSize"));
  Check(TileSize->GetWidthOverride()==126&&TileSize->GetHeightOverride()==118&&IconSize->GetWidthOverride()==64&&IconSize->GetHeightOverride()==64&&Title->GetAutoWrapText()&&DescSize->GetVisibility()==ESlateVisibility::Collapsed,TEXT("awakening grid uses compact wrapped-name icons without inline descriptions"));
  Check(Button&&Button->GetToolTipText().ToString()==TEXT("Power Training (Legacy)\nVerified legacy effect"),TEXT("legacy tooltip replaces reused native description"));
  Check(FindFProperty<FTextProperty>(T->GeneratedClass,TEXT("DisplayName"))->GetPropertyValue_InContainer(Tiles[1]).ToString()==TEXT("Original")&&FindFProperty<FTextProperty>(T->GeneratedClass,TEXT("DisplayName"))->GetPropertyValue_InContainer(Tiles[2]).ToString()==TEXT("Original"),TEXT("legacy publication preserves other IDs and headings"));
  auto* Filter=Tile->FindFunction(TEXT("OSPlus_ApplyFilter"));FStructOnScope FilterArgs(Filter);FindFProperty<FStrProperty>(Filter,TEXT("SearchText"))->SetPropertyValue_InContainer(FilterArgs.GetStructMemory(),TEXT("legacy"));Tile->ProcessEvent(Filter,FilterArgs.GetStructMemory());Check(Tile->GetVisibility()==ESlateVisibility::Visible,TEXT("legacy label participates in search"));
  FindFProperty<FStrProperty>(Filter,TEXT("SearchText"))->SetPropertyValue_InContainer(FilterArgs.GetStructMemory(),TEXT("unrelated"));Tile->ProcessEvent(Filter,FilterArgs.GetStructMemory());Check(Tile->GetVisibility()==ESlateVisibility::Collapsed,TEXT("legacy search still excludes nonmatching text"));
  B(TEXT("IsOpen"),true);B(TEXT("CanOpen"),true);B(TEXT("CanChooseAwakening"),true);FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,2);
  Call(TEXT("OSPlus_RefreshSetup"));auto* GridSize=CastChecked<USizeBox>(W->WidgetTree->FindWidget(TEXT("GridMaximum")));auto* InspectSize=CastChecked<USizeBox>(W->WidgetTree->FindWidget(TEXT("InspectionSize")));
  Check(GridSize->GetMinDesiredHeight()==330&&GridSize->GetMaxDesiredHeight()==370&&InspectSize->GetHeightOverride()==140&&InspectSize->GetVisibility()==ESlateVisibility::HitTestInvisible,TEXT("awakening page has map-sized catalog and visible expanded inspection area"));
  auto* Hover=Tile->FindFunction(TEXT("OSPlus_SetHovered"));FStructOnScope HoverArgs(Hover);FindFProperty<FBoolProperty>(Hover,TEXT("Value"))->SetPropertyValue_InContainer(HoverArgs.GetStructMemory(),true);Tile->ProcessEvent(Hover,HoverArgs.GetStructMemory());
  Check(CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("InspectionName")))->GetText().ToString()==TEXT("Power Training (Legacy)")&&CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("InspectionDescription")))->GetText().ToString()==TEXT("Verified legacy effect"),TEXT("hover details use legacy publication"));
  Check(W->WidgetTree->FindWidget(TEXT("InspectionBody"))->GetVisibility()==ESlateVisibility::HitTestInvisible&&CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("InspectionDescription")))->GetAutoWrapText(),TEXT("legacy hover body is visible with wrapping description"));
  for(uint8 Kind:{uint8(1),uint8(4)}) {FindFProperty<FByteProperty>(T->GeneratedClass,TEXT("ItemKind"))->SetPropertyValue_InContainer(Tile,Kind);Tile->ProcessEvent(Tile->FindFunction(TEXT("OSPlus_UpdateTilePresentation")),nullptr);
   Check(TileSize->GetWidthOverride()==(Kind==4?190:74)&&TileSize->GetHeightOverride()==(Kind==4?144:106)&&IconSize->GetWidthOverride()==(Kind==4?180:64)&&IconSize->GetHeightOverride()==(Kind==4?92:64)&&DescSize->GetVisibility()==ESlateVisibility::Collapsed,Kind==4?TEXT("map presentation dimensions remain unchanged"):TEXT("character presentation dimensions remain unchanged"));}
  FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,4);Call(TEXT("OSPlus_RefreshSetup"));Check(InspectSize->GetHeightOverride()==38,TEXT("leaving awakenings restores the original inspection height"));
 }
 return Errors.IsEmpty()?FString::Printf(TEXT("PASS %d completion interaction checks; native gameplay and rendered appearance require game validation"),Passed):TEXT("ERROR: ")+Errors;
}
