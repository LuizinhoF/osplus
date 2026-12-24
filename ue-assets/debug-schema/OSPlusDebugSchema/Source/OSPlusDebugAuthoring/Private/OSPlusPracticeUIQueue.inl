// Additive queue page. All interaction stays in stock cooked UMG; service
// ownership and stop/wait/start decisions stay in party_practice_queue.lua.
#include "PracticeQueueSchema.h"
#include "Components/ScrollBoxSlot.h"
namespace PracticeUI {
constexpr int32 QueueRows=6;
constexpr float QueueWidth=480.f;
FString QN(const TCHAR* Prefix,int32 I) { return FString::Printf(TEXT("%s%d"),Prefix,I); }
bool QueueAppend(UBlueprint* BP,const TCHAR* Fn,const TCHAR* Call,FString& Errors) {
 if(OneCall(BP,Fn,Call)) return true;
 Graph G(BP,FindGraph(BP,Fn)); auto* End=G.Pin(G.Result,UEdGraphSchema_K2::PN_Execute);
 auto Links=End->LinkedTo; End->BreakAllPinLinks(); auto* C=G.Own(Call);
 for(auto* E:Links) G.Link(E,C->GetExecPin()); G.End(C->GetThenPin()); return Check(G,Errors);
}
UEdGraphPin* QueueLocalized(Graph& G,const TCHAR* En,const TCHAR* Pt) {
 auto* S=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));
 G.Lit(S,TEXT("A"),Pt); G.Lit(S,TEXT("B"),En); G.Link(G.Get(TEXT("QueuePortuguese")),G.Pin(S,TEXT("bPickA")));
 return G.FromString(S->GetReturnValuePin());
}
bool QueueFunctions(UWidgetBlueprint* P,FString& Errors,bool BindEvents) {
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_ReadQueueMode"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Mode"))));
  struct Spec {const TCHAR* Property;const TCHAR* StateName;UClass* Library;const TCHAR* Function;const TCHAR* Pin;};
  Spec Fields[]={
   {TEXT("ID"),TEXT("QueueModeId"),UOdyUINameBindingFunctionLibrary::StaticClass(),TEXT("NameBinding_GetValue"),TEXT("NameBinding")},
   {TEXT("Title"),TEXT("QueueModeTitle"),UOdyUITextBindingFunctionLibrary::StaticClass(),TEXT("TextBinding_GetValue"),TEXT("TextBinding")},
   {TEXT("Subtitle"),TEXT("QueueModeSubtitle"),UOdyUITextBindingFunctionLibrary::StaticClass(),TEXT("TextBinding_GetValue"),TEXT("TextBinding")},
   {TEXT("DisplayOrder"),TEXT("QueueModeOrder"),UOdyUIIntBindingFunctionLibrary::StaticClass(),TEXT("IntBinding_GetValue"),TEXT("IntBinding")},
   {TEXT("MatchmakingPolicy"),TEXT("QueueModePolicy"),UOdyUIIntBindingFunctionLibrary::StaticClass(),TEXT("IntBinding_GetValue"),TEXT("IntBinding")},
   {TEXT("IsLocked"),TEXT("QueueModeLocked"),UOdyUIBoolBindingFunctionLibrary::StaticClass(),TEXT("BoolBinding_GetValue"),TEXT("BoolBinding")},
   {TEXT("IsSpectating"),TEXT("QueueModeSpectating"),UOdyUIBoolBindingFunctionLibrary::StaticClass(),TEXT("BoolBinding_GetValue"),TEXT("BoolBinding")},
   {TEXT("LockReason"),TEXT("QueueModeLockReason"),UOdyUITextBindingFunctionLibrary::StaticClass(),TEXT("TextBinding_GetValue"),TEXT("TextBinding")}
  };
  for(const auto& F:Fields) {
   auto* C=G.Call(F.Library,F.Function); G.Link(G.Get(F.Property,UPMGameModeUIData::StaticClass(),G.In(TEXT("Mode"))),G.Pin(C,F.Pin));
   E=G.Set(E,F.StateName,C->GetReturnValuePin());
  }
  G.End(E); if(!Check(G,Errors)) return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetQueueRow"))); auto* E=G.Start();
  for(int I=0;I<QueueRows;++I) {
   auto* N=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt")); G.Link(G.In(TEXT("Index")),G.Pin(N,TEXT("A"))); G.Lit(N,TEXT("B"),*FString::FromInt(I));
   auto* B=G.Branch(E,N->GetReturnValuePin()); auto* Row=G.Set(B->GetThenPin(),*QN(TEXT("QueueId"),I),G.In(TEXT("Id")));
   Row=G.Set(Row,*QN(TEXT("QueueSelected"),I),G.In(TEXT("Selected")));
   Row=G.Set(Row,*QN(TEXT("QueueAllowed"),I),G.Binary(TEXT("BooleanAND"),G.In(TEXT("Allowed")),G.Unary(TEXT("Not_PreBool"),G.In(TEXT("Selected")))));
   Row=G.SetText(Row,*QN(TEXT("QueueTitle"),I),G.FromString(G.In(TEXT("TitleText"))));
   Row=G.SetText(Row,*QN(TEXT("QueueDetail"),I),G.FromString(G.In(TEXT("DetailText"))));
   Row=DesktopStyleBranch(G,Row,*QN(TEXT("QueueRow"),I),G.In(TEXT("Selected")));
   auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty")); G.Link(G.In(TEXT("Id")),G.Pin(Empty,TEXT("InString")));
   auto* HasId=G.Branch(Row,G.Unary(TEXT("Not_PreBool"),Empty->GetReturnValuePin()));
   G.End(G.Visible(HasId->GetElsePin(),G.Get(*QN(TEXT("QueueRow"),I)),TEXT("Collapsed")));
   auto* Current=G.Branch(HasId->GetThenPin(),G.In(TEXT("Selected")));
   G.End(G.Visible(Current->GetThenPin(),G.Get(*QN(TEXT("QueueRow"),I)),TEXT("HitTestInvisible")));
   G.End(G.Visible(Current->GetElsePin(),G.Get(*QN(TEXT("QueueRow"),I)),TEXT("Visible"))); E=B->GetElsePin();
  }
  G.End(E); if(!Check(G,Errors)) return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_QueueRequest"))); auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));
  E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),5)); E=G.Guard(E,G.Get(TEXT("CanOpen")));
  E=G.Guard(E,G.Get(TEXT("CanManageQueue"))); E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("QueueBusy"))));
  E=G.Set(E,TEXT("QueuePendingId"),G.In(TEXT("Id"))); E=G.Set(E,TEXT("QueuePendingAction"),G.In(TEXT("Action")));
  E=G.Set(E,TEXT("QueuePendingRevision"),G.Get(TEXT("SessionRevision"))); E=G.Set(E,TEXT("QueueBusy"),nullptr,TEXT("true"));
  G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshQueuePage")))); if(!Check(G,Errors)) return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_RefreshQueuePage"))); auto* E=G.Start();
  auto* Q=G.IsKind(G.Get(TEXT("ActiveKind")),5);
  E=DesktopVisibility(G,E,TEXT("QueueButton"),G.Get(TEXT("CanOpen")));
  E=DesktopStyleBranch(G,E,TEXT("QueueButton"),Q);
  E=DesktopVisibility(G,E,TEXT("QueuePanel"),Q);
  auto* Available=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanManageQueue")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("QueueBusy")))));
  for(int I=0;I<QueueRows;++I) E=G.Enabled(E,G.Get(*QN(TEXT("QueueRow"),I)),G.Binary(TEXT("BooleanOR"),G.Get(*QN(TEXT("QueueSelected"),I)),G.Binary(TEXT("BooleanAND"),Available,G.Get(*QN(TEXT("QueueAllowed"),I)))));
  E=G.Enabled(E,G.Get(TEXT("QueueCancel")),G.Binary(TEXT("BooleanAND"),Available,G.Get(TEXT("QueueCanCancel"))));
  E=G.SetText(E,TEXT("QueueButtonLabel"),QueueLocalized(G,TEXT("QUEUE"),TEXT("FILA")));
  E=G.SetText(E,TEXT("QueueCancelLabel"),QueueLocalized(G,TEXT("STOP SEARCH"),TEXT("CANCELAR BUSCA")));
  E=G.SetText(E,TEXT("QueueHelp"),QueueLocalized(G,TEXT("Choose a mode to find a match while you practice."),TEXT("Escolha um modo para buscar uma partida enquanto treina.")));
  E=G.SetText(E,TEXT("CharacterButtonLabel"),QueueLocalized(G,TEXT("CHARACTERS"),TEXT("PERSONAGENS")));
  E=G.SetText(E,TEXT("AwakeningButtonLabel"),QueueLocalized(G,TEXT("AWAKENINGS"),TEXT("DESPERTARES")));
  E=G.SetText(E,TEXT("MapButtonLabel"),QueueLocalized(G,TEXT("MAPS"),TEXT("MAPAS")));
  E=G.SetText(E,TEXT("ShortcutsButtonLabel"),QueueLocalized(G,TEXT("HOTKEYS"),TEXT("ATALHOS")));
  auto* B=G.Branch(E,Q); G.End(B->GetElsePin());
  E=G.Visible(B->GetThenPin(),G.Get(TEXT("PickerBody")),TEXT("Collapsed"));
  E=G.SetText(E,TEXT("Title"),QueueLocalized(G,TEXT("FIND A MATCH"),TEXT("BUSCAR PARTIDA"))); G.End(E);
  if(!Check(G,Errors)) return false;
 }
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_SetQueueState"))); auto* E=G.Start();
  for(const TCHAR* N:{TEXT("CanManageQueue"),TEXT("QueueBusy"),TEXT("QueueCanCancel"),TEXT("QueuePortuguese")}) E=G.Set(E,N,G.In(N));
  E=G.SetText(E,TEXT("QueueStatus"),G.FromString(G.In(TEXT("Status")))); G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshQueuePage")))); if(!Check(G,Errors)) return false;
 }
 if(BindEvents) {
  Graph G(P,Events(P)); auto* Nav=Bound(G,TEXT("QueueButton"),TEXT("OnClicked")); auto* N=G.Own(TEXT("OSPlus_Navigate")); G.Lit(N,TEXT("Kind"),TEXT("5")); G.Chain(G.Pin(Nav,UEdGraphSchema_K2::PN_Then),N);
  for(int I=0;I<QueueRows;++I) {
   auto* B=Bound(G,*QN(TEXT("QueueRow"),I),TEXT("OnClicked")); auto* E=G.Guard(G.Pin(B,UEdGraphSchema_K2::PN_Then),G.Get(*QN(TEXT("QueueAllowed"),I)));
   auto* C=G.Own(TEXT("OSPlus_QueueRequest")); G.Lit(C,TEXT("Action"),TEXT("1")); G.Link(G.Get(*QN(TEXT("QueueId"),I)),G.Pin(C,TEXT("Id"))); G.Chain(E,C);
  }
  auto* B=Bound(G,TEXT("QueueCancel"),TEXT("OnClicked")); auto* E=G.Guard(G.Pin(B,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("QueueCanCancel")));
  auto* C=G.Own(TEXT("OSPlus_QueueRequest")); G.Lit(C,TEXT("Action"),TEXT("2")); G.Chain(E,C);
  if(!Check(G,Errors)) return false;
 }
 // Native fonts supplied by the existing adapter also cover all new labels.
 {
  Graph G(P,FindGraph(P,TEXT("OSPlus_QueueFonts"))); auto* E=G.Start();
  TArray<FString> Labels={TEXT("QueueButtonLabel"),TEXT("QueueHelp"),TEXT("QueueStatus"),TEXT("QueueCancelLabel")};
  for(int I=0;I<QueueRows;++I) {Labels.Add(QN(TEXT("QueueTitle"),I));Labels.Add(QN(TEXT("QueueDetail"),I));}
  E=G.Guard(E,G.Valid(G.Get(TEXT("BodyFont"))));
  for(const auto& N:Labels) E=FontForText(G,E,*N,G.Get(TEXT("BodyFont")));
  G.End(E); if(!Check(G,Errors)) return false;
 }
 return QueueAppend(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshQueuePage"),Errors)
  && QueueAppend(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_QueueFonts"),Errors);
}
bool QueueLayout(UWidgetBlueprint* P,FString& Errors) {
 auto* Tree=P->WidgetTree.Get(); auto* Nav=Cast<UHorizontalBox>(Tree->FindWidget(TEXT("DesktopNavigation")));
 auto* ShellSize=Cast<USizeBox>(Tree->FindWidget(TEXT("PopoverSize")));
 auto* Status=Cast<UTextBlock>(Tree->FindWidget(TEXT("StatusText")));
 auto* Wrap=FindFProperty<FFloatProperty>(UTextBlock::StaticClass(),TEXT("WrapTextAt"));
 if(!Nav||!ShellSize||!Status||!Wrap) {Errors+=TEXT("queue layout baseline missing; ");return false;}
 ShellSize->SetWidthOverride(QueueWidth); Status->SetMinDesiredWidth(QueueWidth);
 for(int I=0;I<Nav->GetChildrenCount();++I) {
  auto* Slot=Cast<UHorizontalBoxSlot>(Nav->GetChildAt(I)->Slot); if(!Slot) return false;
  Slot->SetSize(FSlateChildSize(ESlateSizeRule::Automatic)); Slot->SetPadding(FMargin(0,0,I+1==Nav->GetChildrenCount()?0:4,0));
 }
 auto TextLayout=[&](const TCHAR* Name,float Width) {
  auto* T=Cast<UTextBlock>(Tree->FindWidget(Name)); if(!T) return false;
  // UE5.1 has no public WrapTextAt setter. Set the authored reflected value;
  // fixed wrapping participates in the first Slate prepass, unlike AutoWrap.
  T->SetAutoWrapText(false); Wrap->SetPropertyValue_InContainer(T,Width); T->SetJustification(ETextJustify::Left); return true;
 };
 if(!TextLayout(TEXT("QueueHelp"),QueueWidth)||!TextLayout(TEXT("QueueStatus"),QueueWidth)) return false;
 for(int I=0;I<QueueRows;++I) {
  auto* Row=Cast<UButton>(Tree->FindWidget(*QN(TEXT("QueueRow"),I)));
  auto* Column=Tree->FindWidget(*QN(TEXT("QueueColumn"),I));
  auto* Content=Column?Cast<UButtonSlot>(Column->Slot):nullptr;
  auto* Slot=Row?Cast<UScrollBoxSlot>(Row->Slot):nullptr;
  if(!Row||!Content||!Slot||!TextLayout(*QN(TEXT("QueueTitle"),I),430)||!TextLayout(*QN(TEXT("QueueDetail"),I),430)) return false;
  Content->SetHorizontalAlignment(HAlign_Fill);Content->SetVerticalAlignment(VAlign_Center);
  Slot->SetHorizontalAlignment(HAlign_Fill);Slot->SetPadding(FMargin(0,0,0,6));
  for(const TCHAR* Prefix:{TEXT("QueueTitle"),TEXT("QueueDetail")})
   CastChecked<UVerticalBoxSlot>(Tree->FindWidget(*QN(Prefix,I))->Slot)->SetHorizontalAlignment(HAlign_Fill);
  if(!P->NewVariables.ContainsByPredicate([&](const FBPVariableDescription& V){return V.VarName==FName(*QN(TEXT("QueueSelected"),I));})) State(P,*QN(TEXT("QueueSelected"),I),Bool());
 }
 return true;
}
}
FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUIQueue() {
 using namespace PracticeUI; auto* P=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));
 if(!P||!FindGraph(P,TEXT("OSPlus_Navigate"))) return TEXT("ERROR: desktop picker missing");
 const bool Existing=FindGraph(P,TEXT("OSPlus_SetQueueState"))!=nullptr;
 if(Existing) {
  FString Errors;
  if(!QueueLayout(P,Errors)) return TEXT("ERROR: ")+Errors;
  for(const TCHAR* Fn:{TEXT("OSPlus_ReadQueueMode"),TEXT("OSPlus_SetQueueRow"),TEXT("OSPlus_QueueRequest"),TEXT("OSPlus_RefreshQueuePage"),TEXT("OSPlus_SetQueueState"),TEXT("OSPlus_QueueFonts")})
   if(!DesktopReset(P,Fn)) return FString(TEXT("ERROR: queue graph missing "))+Fn;
  if(!Compile(P,Errors)||!QueueFunctions(P,Errors,false)||!Compile(P,Errors)) return TEXT("ERROR: ")+Errors;
  if(!Save(P)) return TEXT("ERROR: saving queue layout update");return TEXT("OK: queue layout/localization refreshed; existing event bindings preserved");
 }
 auto* Tree=P->WidgetTree.Get(); auto* Nav=Cast<UHorizontalBox>(Tree->FindWidget(TEXT("DesktopNavigation"))); auto* Body=Cast<UVerticalBox>(Tree->FindWidget(TEXT("PopoverBody")));
 if(!Nav||!Body) return TEXT("ERROR: desktop navigation missing");
 auto* ButtonQ=Button(Tree,TEXT("QueueButton"),TEXT("QUEUE"),11); ButtonQ->SetStyle(DesktopButtonStyle()); ButtonQ->SetVisibility(ESlateVisibility::Collapsed);
 Nav->AddChildToHorizontalBox(ButtonQ)->SetPadding(FMargin(4,0,0,0));
 auto* Panel=Widget<UVerticalBox>(Tree,TEXT("QueuePanel")); Panel->SetVisibility(ESlateVisibility::Collapsed);
 auto* QueueSlot=CastChecked<UVerticalBoxSlot>(Body->InsertChildAt(Body->GetChildIndex(Tree->FindWidget(TEXT("StatusSize"))),Panel));
 QueueSlot->SetPadding(FMargin(0,8,0,12));
 auto* Help=Label(Tree,TEXT("QueueHelp"),TEXT("Choose a mode to find a match while you practice."),12); Help->SetAutoWrapText(true); Help->SetColorAndOpacity(FLinearColor(.62,.73,.81));
 Panel->AddChildToVerticalBox(Help)->SetPadding(FMargin(0,0,0,12));
 auto* Status=Label(Tree,TEXT("QueueStatus"),TEXT(""),13); Status->SetAutoWrapText(true); Status->SetColorAndOpacity(FLinearColor(.3,.9,.77));
 Panel->AddChildToVerticalBox(Status)->SetPadding(FMargin(0,0,0,10));
 auto* Scroll=Widget<UScrollBox>(Tree,TEXT("QueueScroll")); auto* Size=Widget<USizeBox>(Tree,TEXT("QueueSize")); Size->SetMaxDesiredHeight(280); Size->AddChild(Scroll); Panel->AddChildToVerticalBox(Size);
 for(int I=0;I<QueueRows;++I) {
  auto* B=Widget<UButton>(Tree,*QN(TEXT("QueueRow"),I)); B->SetStyle(DesktopButtonStyle()); B->SetVisibility(ESlateVisibility::Collapsed); B->SetIsEnabled(false);
  auto* Column=Widget<UVerticalBox>(Tree,*QN(TEXT("QueueColumn"),I)); B->AddChild(Column);
  auto* T=Label(Tree,*QN(TEXT("QueueTitle"),I),TEXT(""),15); Column->AddChildToVerticalBox(T)->SetPadding(FMargin(8,3,8,3));
  auto* D=Label(Tree,*QN(TEXT("QueueDetail"),I),TEXT(""),11); D->SetAutoWrapText(true); D->SetColorAndOpacity(FLinearColor(.62,.73,.81)); Column->AddChildToVerticalBox(D)->SetPadding(FMargin(8,0,8,3));
  Scroll->AddChild(B);
  State(P,*QN(TEXT("QueueId"),I),Str()); State(P,*QN(TEXT("QueueAllowed"),I),Bool());
 }
 auto* Cancel=Button(Tree,TEXT("QueueCancel"),TEXT("STOP SEARCH"),12); Cancel->SetStyle(DesktopButtonStyle()); Panel->AddChildToVerticalBox(Cancel)->SetPadding(FMargin(0,12,0,0));
 for(const TCHAR* N:{TEXT("CanManageQueue"),TEXT("QueueBusy"),TEXT("QueueCanCancel"),TEXT("QueuePortuguese"),TEXT("QueueModeLocked"),TEXT("QueueModeSpectating")}) State(P,N,Bool());
 for(const TCHAR* N:{TEXT("QueuePendingRevision"),TEXT("QueueModeOrder"),TEXT("QueueModePolicy")}) State(P,N,Int());
 State(P,TEXT("QueuePendingAction"),Byte()); State(P,TEXT("QueuePendingId"),Str()); State(P,TEXT("QueueModeId"),Name());
 for(const TCHAR* N:{TEXT("QueueModeTitle"),TEXT("QueueModeSubtitle"),TEXT("QueueModeLockReason")}) State(P,N,Text());
 Declare(P,TEXT("OSPlus_ReadQueueMode"),{{TEXT("Mode"),Obj(UPMGameModeUIData::StaticClass())}});
 Declare(P,TEXT("OSPlus_SetQueueRow"),{{TEXT("Index"),Int()},{TEXT("Id"),Str()},{TEXT("TitleText"),Str()},{TEXT("DetailText"),Str()},{TEXT("Allowed"),Bool()},{TEXT("Selected"),Bool()}});
 Declare(P,TEXT("OSPlus_SetQueueState"),{{TEXT("CanManageQueue"),Bool()},{TEXT("QueueBusy"),Bool()},{TEXT("QueueCanCancel"),Bool()},{TEXT("QueuePortuguese"),Bool()},{TEXT("Status"),Str()}});
 Declare(P,TEXT("OSPlus_QueueRequest"),{{TEXT("Id"),Str()},{TEXT("Action"),Byte()}});
 Declare(P,TEXT("OSPlus_RefreshQueuePage"),{}); Declare(P,TEXT("OSPlus_QueueFonts"),{});
 FString Errors; if(!QueueLayout(P,Errors)||!Compile(P,Errors)||!QueueFunctions(P,Errors,true)||!Compile(P,Errors)) return TEXT("ERROR: ")+Errors;
 if(!Save(P)) return TEXT("ERROR: saving queue picker"); return TEXT("OK: queue page and native binding snapshot saved");
}
FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIQueue() {
 using namespace PracticeUI; auto* P=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); FString Errors;
 if(!P||!Compile(P,Errors)) return TEXT("ERROR: ")+Errors;
 TStrongObjectPtr<UUserWidget> Hold(NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass)); auto* W=Hold.Get();
 if(!W||!W->Initialize()) return TEXT("ERROR: queue fixture initialization");
 for(const TCHAR* N:{TEXT("IsOpen"),TEXT("CanOpen"),TEXT("CanChooseCharacter"),TEXT("CanManageQueue"),TEXT("QueueBusy"),TEXT("QueueCanCancel"),TEXT("QueuePortuguese"),TEXT("QueueModeLocked")})
  if(!FindFProperty<FBoolProperty>(P->GeneratedClass,N)) return FString(TEXT("ERROR: queue bool missing "))+N;
 for(const TCHAR* N:{TEXT("ActiveKind"),TEXT("QueuePendingAction")})
  if(!FindFProperty<FByteProperty>(P->GeneratedClass,N)) return FString(TEXT("ERROR: queue byte missing "))+N;
 for(const TCHAR* N:{TEXT("OSPlus_QueueRequest"),TEXT("OSPlus_SetQueueState"),TEXT("OSPlus_Navigate"),TEXT("OSPlus_ReadQueueMode")})
  if(!W->FindFunction(N)) return FString(TEXT("ERROR: queue function missing "))+N;
 auto* QueueButton=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("QueueButton")));
 auto* CharacterButton=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("CharacterButton")));
 auto* Cancel=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("QueueCancel")));
 auto* Panel=W->WidgetTree->FindWidget(TEXT("QueuePanel")); auto* Body=W->WidgetTree->FindWidget(TEXT("PickerBody"));
 auto* Title=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("Title")));
 auto* QueueLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("QueueButtonLabel")));
 auto* CancelLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("QueueCancelLabel")));
 auto* Help=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("QueueHelp")));
 auto* CharacterLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("CharacterButtonLabel")));
 auto* AwakeningLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("AwakeningButtonLabel")));
 auto* MapLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("MapButtonLabel")));
 auto* KeysLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("ShortcutsButtonLabel")));
 auto* CurrentRow=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("QueueRow0")));
 if(!QueueButton||!CharacterButton||!Cancel||!Panel||!Body||!Title||!QueueLabel||!CancelLabel||!Help||!CharacterLabel||!AwakeningLabel||!MapLabel||!KeysLabel||!CurrentRow) return TEXT("ERROR: queue fixture widgets");
 TArray<FString> Passed; auto Require=[&](bool OK,const TCHAR* Label){if(OK) Passed.Add(Label);else Errors+=FString(Label)+TEXT(" failed; ");};
 Require(OneCall(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshQueuePage"))&&OneCall(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_QueueFonts")),TEXT("queue upgrades preserve one shared refresh/font extension"));
 auto BoolSet=[&](const TCHAR* N,bool V){FindFProperty<FBoolProperty>(P->GeneratedClass,N)->SetPropertyValue_InContainer(W,V);};
 auto ByteSet=[&](const TCHAR* N,uint8 V){FindFProperty<FByteProperty>(P->GeneratedClass,N)->SetPropertyValue_InContainer(W,V);};
 auto Action=[&](){return FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("QueuePendingAction"))->GetPropertyValue_InContainer(W);};
 auto Kind=[&](){return FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->GetPropertyValue_InContainer(W);};
 auto Request=[&](){auto* F=W->FindFunction(TEXT("OSPlus_QueueRequest"));FStructOnScope Args(F);FindFProperty<FStrProperty>(F,TEXT("Id"))->SetPropertyValue_InContainer(Args.GetStructMemory(),TEXT("queue:test"));FindFProperty<FByteProperty>(F,TEXT("Action"))->SetPropertyValue_InContainer(Args.GetStructMemory(),1);W->ProcessEvent(F,Args.GetStructMemory());};
 auto State=[&](bool Host,bool Busy,bool CanCancel,bool Pt){
  auto* F=W->FindFunction(TEXT("OSPlus_SetQueueState")); FStructOnScope Args(F);
  const TCHAR* Names[]={TEXT("CanManageQueue"),TEXT("QueueBusy"),TEXT("QueueCanCancel"),TEXT("QueuePortuguese")};const bool Values[]={Host,Busy,CanCancel,Pt};
  for(int I=0;I<4;++I) FindFProperty<FBoolProperty>(F,Names[I])->SetPropertyValue_InContainer(Args.GetStructMemory(),Values[I]);
  W->ProcessEvent(F,Args.GetStructMemory());
 };
 BoolSet(TEXT("IsOpen"),true); BoolSet(TEXT("CanOpen"),true); BoolSet(TEXT("CanChooseCharacter"),true); ByteSet(TEXT("ActiveKind"),5);
 State(false,false,false,false); Request();
 Require(Action()==0&&QueueButton->GetVisibility()==ESlateVisibility::Visible&&Panel->GetVisibility()==ESlateVisibility::Visible&&!Cancel->GetIsEnabled(),TEXT("guest can inspect queue state while mutation is denied"));
 State(true,false,false,false); ByteSet(TEXT("ActiveKind"),1); QueueButton->OnClicked.Broadcast();
 Require(Kind()==5&&Panel->GetVisibility()==ESlateVisibility::Visible&&Body->GetVisibility()==ESlateVisibility::Collapsed&&Title->GetText().ToString()==TEXT("FIND A MATCH"),TEXT("queue tab opens its composed page"));
 CharacterButton->OnClicked.Broadcast();
 Require(Kind()==1&&Panel->GetVisibility()==ESlateVisibility::Collapsed&&Body->GetVisibility()==ESlateVisibility::Visible,TEXT("queue tab returns to characters without closing"));
 QueueButton->OnClicked.Broadcast(); Request();
 Require(Action()==1&&FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("QueueBusy"))->GetPropertyValue_InContainer(W),TEXT("host request enters busy mailbox"));
 ByteSet(TEXT("QueuePendingAction"),0);Request(); Require(Action()==0,TEXT("busy request coalesced"));
 State(true,false,false,false);Cancel->OnClicked.Broadcast();Require(Action()==0&&!Cancel->GetIsEnabled(),TEXT("cancel denied without active search"));
 State(true,false,true,false);Cancel->OnClicked.Broadcast();Require(Action()==2,TEXT("cancel emits stop action"));
 ByteSet(TEXT("QueuePendingAction"),0);State(true,false,true,true);
 Require(QueueLabel->GetText().ToString()==TEXT("FILA")&&CancelLabel->GetText().ToString()==TEXT("CANCELAR BUSCA")&&Title->GetText().ToString()==TEXT("BUSCAR PARTIDA")&&Help->GetText().ToString().StartsWith(TEXT("Escolha um modo")),TEXT("queue page uses PT-BR labels"));
 Require(CharacterLabel->GetText().ToString()==TEXT("PERSONAGENS")&&AwakeningLabel->GetText().ToString()==TEXT("DESPERTARES")&&MapLabel->GetText().ToString()==TEXT("MAPAS")&&KeysLabel->GetText().ToString()==TEXT("ATALHOS"),TEXT("persistent tabs use PT-BR labels"));
 State(true,false,true,false);
 Require(QueueLabel->GetText().ToString()==TEXT("QUEUE")&&CancelLabel->GetText().ToString()==TEXT("STOP SEARCH")&&Title->GetText().ToString()==TEXT("FIND A MATCH"),TEXT("queue page restores English labels"));
 Require(CharacterLabel->GetText().ToString()==TEXT("CHARACTERS")&&AwakeningLabel->GetText().ToString()==TEXT("AWAKENINGS")&&MapLabel->GetText().ToString()==TEXT("MAPS")&&KeysLabel->GetText().ToString()==TEXT("HOTKEYS"),TEXT("persistent tabs restore English labels"));
 {
  auto* Fn=W->FindFunction(TEXT("OSPlus_SetQueueRow")); FStructOnScope Params(Fn);
  FindFProperty<FStrProperty>(Fn,TEXT("Id"))->SetPropertyValue_InContainer(Params.GetStructMemory(),TEXT("queue:current"));
  FindFProperty<FBoolProperty>(Fn,TEXT("Allowed"))->SetPropertyValue_InContainer(Params.GetStructMemory(),true);
  FindFProperty<FBoolProperty>(Fn,TEXT("Selected"))->SetPropertyValue_InContainer(Params.GetStructMemory(),true);
  W->ProcessEvent(Fn,Params.GetStructMemory());State(true,false,true,false);CurrentRow->OnClicked.Broadcast();
  Require(Action()==0&&CurrentRow->GetIsEnabled()&&CurrentRow->GetVisibility()==ESlateVisibility::HitTestInvisible,TEXT("current queue keeps active visuals without dispatching another request"));
 }
 BoolSet(TEXT("IsOpen"),false);Request();Require(Action()==0,TEXT("closed picker denies queue request"));
 auto* Mode=NewObject<UPMGameModeUIData>();Mode->ID.InitialValue=TEXT("queue:test");Mode->Title.InitialValue=FText::FromString(TEXT("Test"));Mode->IsLocked.InitialValue=true;
 auto* F=W->FindFunction(TEXT("OSPlus_ReadQueueMode"));FStructOnScope Args(F);FindFProperty<FObjectProperty>(F,TEXT("Mode"))->SetObjectPropertyValue_InContainer(Args.GetStructMemory(),Mode);W->ProcessEvent(F,Args.GetStructMemory());
 Require(FindFProperty<FNameProperty>(P->GeneratedClass,TEXT("QueueModeId"))->GetPropertyValue_InContainer(W)==TEXT("queue:test")&&FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("QueueModeLocked"))->GetPropertyValue_InContainer(W),TEXT("typed native mode snapshot"));
 return Errors.IsEmpty()?FString::Printf(TEXT("PASS %d queue controls: %s. Live service and rendering remain acceptance tests."),Passed.Num(),*FString::Join(Passed,TEXT(", "))):TEXT("ERROR: ")+Errors;
}
