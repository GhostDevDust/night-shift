#include "NSPlayerController.h"
#include "NSUI.h"
#include "NSStory.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "NSQuests.h"
#include "NSQuestBoard.h"
#include "NSGrate.h"
#include "NSStealth.h"
#include "NSTail.h"
#include "NSChase.h"
#include "NSCarry.h"
#include "NSFloors.h"
#include "Containers/Ticker.h"
#include "Kismet/GameplayStatics.h"
#include "NSRig.h"
#include "NightShift.h"
#include "NSAssets.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "TimerManager.h"
#include "HAL/IConsoleManager.h"
#include "UnrealClient.h"
#include "Widgets/SWeakWidget.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"

void ANSPlayerController::BeginPlay()
{
	Super::BeginPlay();
	// the engine's own on-screen notices ("Preparing SoundWaves...") don't belong in the game
	GAreScreenMessagesEnabled = false;
	if (!IsLocalController() || !GEngine || !GEngine->GameViewport) return;
	SAssignNew(HudWidget, SNSHud).PC(this);
	GEngine->GameViewport->AddViewportWidgetContent(HudWidget.ToSharedRef(), 10);
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	// came up out of the tunnels: start black, find the grate, fade in
	if (UNSCarry* C = UNSCarry::Get(this); C && C->bArriving)
	{
		C->bArriving = false;
		TravelStop = C->ArriveAt;
		C->ArriveAt.Reset();
		bPlaceOnArrival = true;
		TravelPhase = 2;
		TravelT = 0.f;
		if (UNSStory* S = UNSStory::Get(this)) { S->TravelBlack = 1.f; S->bPauseToasts = true; }
	}
	// the pause menu sent us here: set the scene up while it's black, then fade in
	else if (C && C->bWarping)
	{
		C->bWarping = false;
		WarpToast = C->WarpName;
		TArray<FString> Cmds = MoveTemp(C->WarpCmds);
		C->WarpCmds.Reset();
		TravelStop.Reset();
		bPlaceOnArrival = false;
		TravelPhase = 2;
		TravelT = -0.4f;           // (a little longer in the dark: the commands run at 0.2 s)
		if (UNSStory* S = UNSStory::Get(this)) { S->TravelBlack = 1.f; S->bPauseToasts = true; }
		RunWarp(MoveTemp(Cmds));
	}
}

void ANSPlayerController::RunWarp(TArray<FString> Cmds)
{
	// "+secs cmd" waits; everything else goes at 0.2 s, in order (once every actor in the level has begun play)
	TMap<float, TArray<FString>> ByTime;
	for (const FString& Raw : Cmds)
	{
		FString Cmd = Raw.TrimStartAndEnd();
		float At = 0.2f;
		FString Secs, Rest;
		if (Cmd.StartsWith(TEXT("+")) && Cmd.Mid(1).Split(TEXT(" "), &Secs, &Rest)) { At = 0.2f + FCString::Atof(*Secs); Cmd = Rest; }
		ByTime.FindOrAdd(At).Add(Cmd);
	}
	TWeakObjectPtr<ANSPlayerController> Self = this;
	for (const auto& It : ByTime)
	{
		TArray<FString> Batch = It.Value;
		FTimerHandle H;
		GetWorldTimerManager().SetTimer(H, [Self, Batch]() {
			if (!Self.IsValid()) return;
			for (const FString& Cmd : Batch) { UE_LOG(LogNightShift, Display, TEXT("warp: %s"), *Cmd); Self->ConsoleCommand(Cmd, true); }
		}, It.Key, false);
	}
}

// ============================================================================================ the tunnels
bool ANSPlayerController::PlaceAtGrate(const FString& StopId)
{
	APawn* P = GetPawn();
	if (!P) return false;
	for (TActorIterator<ANSGrate> It(GetWorld()); It; ++It)
	{
		if (It->StopId != StopId) continue;
		P->SetActorLocation(It->ArrivalPoint(), false, nullptr, ETeleportType::TeleportPhysics);
		SetControlRotation(It->ArrivalFacing());
		It->Duck(0.f);
		return true;
	}
	return true;      // no such grate here: stay at the start
}

void ANSPlayerController::TravelTo(const FString& StopId)
{
	UNSCarry* C = UNSCarry::Get(this);
	if (!C || TravelPhase != 0 || !C->FindStop(StopId)) return;
	CloseGrate();
	TravelStop = StopId;
	TravelPhase = 1;
	TravelT = 0.f;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = true;
	NS::Play2D(this, TEXT("S_Bubble"), 0.6f, 0.55f);
}

void ANSPlayerController::PlayerTick(float Dt)
{
	Super::PlayerTick(Dt);
	if (TravelPhase == 0) return;
	UNSStory* S = UNSStory::Get(this);
	UNSCarry* C = UNSCarry::Get(this);
	TravelT += Dt;
	if (TravelPhase == 1)
	{
		// down through the grate: fade out, a squelch or two in the dark
		if (S) S->TravelBlack = FMath::Clamp(TravelT / 0.7f, 0.f, 1.f);
		if (TravelT > 0.45f && TravelT - Dt <= 0.45f) NS::Play2D(this, TEXT("S_Step1"), 0.5f, 0.6f);
		if (TravelT >= 1.4f)
		{
			const FNSStop* Stop = C ? C->FindStop(TravelStop) : nullptr;
			if (Stop && C && Stop->Map != UNSCarry::MapOf(GetWorld()))
			{
				C->Go(GetWorld(), Stop->Map, TravelStop);       // the other building (this controller goes with the level)
				TravelPhase = 0;
				return;
			}
			bPlaceOnArrival = true;
			TravelPhase = 2;
			TravelT = 0.f;
		}
	}
	if (TravelPhase == 2)
	{
		if (bPlaceOnArrival && GetPawn())
		{
			bPlaceOnArrival = !PlaceAtGrate(TravelStop);
			NS::Play2D(this, TEXT("S_Clank"), 0.35f, 1.4f);
		}
		if (S) S->TravelBlack = FMath::Clamp(1.f - (TravelT - 0.5f) / 0.8f, 0.f, 1.f);
		if (TravelT >= 1.3f && !bPlaceOnArrival)
		{
			TravelPhase = 0;
			if (S) { S->TravelBlack = 0.f; S->bPauseToasts = false; }
			if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = false;
			if (S && !WarpToast.IsEmpty()) { S->Toast(WarpToast, FLinearColor(1.f, .85f, .45f), 4.f); WarpToast.Reset(); }
			if (UNSCarry* Cr = UNSCarry::Get(this))
			{
				if (const FNSStop* Stop = Cr->FindStop(TravelStop); Stop && S) S->Toast(FString::Printf(TEXT("Up through the grate: %s"), *Stop->Name), FLinearColor(.6f, 1.f, .7f), 4.f);
			}
		}
	}
}

void ANSPlayerController::EndPlay(const EEndPlayReason::Type Why)
{
	if (GEngine && GEngine->GameViewport)
	{
		if (HudWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(HudWidget.ToSharedRef());
		if (LaptopWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(LaptopWidget.ToSharedRef());
		if (BoardWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(BoardWidget.ToSharedRef());
		if (GrateWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(GrateWidget.ToSharedRef());
		if (PauseWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(PauseWidget.ToSharedRef());
	}
	PauseWidget.Reset();
	GrateWidget.Reset();
	HudWidget.Reset();
	LaptopWidget.Reset();
	BoardWidget.Reset();
	Super::EndPlay(Why);
}

void ANSPlayerController::OpenLaptop(int32 Tab)
{
	if (LaptopWidget.IsValid() || BoardWidget.IsValid() || GrateWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
	SAssignNew(LaptopWidget, SNSLaptop).PC(this).Tab(Tab)
		.OnClose(SNSLaptop::FOnClose::CreateUObject(this, &ANSPlayerController::CloseLaptop));
	GEngine->GameViewport->AddViewportWidgetContent(LaptopWidget.ToSharedRef(), 20);
	NS::Play2D(this, TEXT("S_Laptop"), 0.7f);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(LaptopWidget);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = true;
}

void ANSPlayerController::CloseLaptop()
{
	if (!LaptopWidget.IsValid()) return;
	TSharedPtr<SNSLaptop> W = LaptopWidget;
	LaptopWidget.Reset();
	// remove next tick: we may be inside the widget's own click handler
	GetWorldTimerManager().SetTimerForNextTick([W]() {
		if (GEngine && GEngine->GameViewport) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
	});
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = false;
}

void ANSPlayerController::OpenRps()
{
	if (RpsWidget.IsValid() || LaptopWidget.IsValid() || BoardWidget.IsValid() || GrateWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
	SAssignNew(RpsWidget, SNSRps).OnDone(SNSRps::FOnDone::CreateUObject(this, &ANSPlayerController::RpsDone));
	GEngine->GameViewport->AddViewportWidgetContent(RpsWidget.ToSharedRef(), 20);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(RpsWidget);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = true;
	NS::Play2D(this, TEXT("S_Laptop"), 0.6f, 0.8f);
}

void ANSPlayerController::PickRps(int32 Hand)
{
	if (RpsWidget.IsValid()) RpsWidget->Pick(Hand);
}

void ANSPlayerController::RpsDone()
{
	TSharedPtr<SNSRps> W = RpsWidget;
	RpsWidget.Reset();
	GetWorldTimerManager().SetTimerForNextTick([W]() {
		if (GEngine && GEngine->GameViewport && W.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
	});
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = false;
	if (UNSStory* S = UNSStory::Get(this)) S->SetStage(ENSStage::GrabMop);
	for (TActorIterator<ANSScene> It(GetWorld()); It; ++It) It->Start();
}

// ============================================================================================ quest board
void ANSPlayerController::OpenBoard(ANSQuestBoard* Board)
{
	if (!Board || BoardWidget.IsValid() || LaptopWidget.IsValid() || RpsWidget.IsValid() || GrateWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
	OpenedBoard = Board;
	SAssignNew(BoardWidget, SNSBoard).PC(this).Board(Board)
		.OnClose(SNSBoard::FOnClose::CreateUObject(this, &ANSPlayerController::CloseBoard));
	GEngine->GameViewport->AddViewportWidgetContent(BoardWidget.ToSharedRef(), 20);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(BoardWidget);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	SetHudVisible(false);
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->bInputLocked = true;
	Board->Open(this);
}

void ANSPlayerController::CloseBoard()
{
	if (!BoardWidget.IsValid()) return;
	TSharedPtr<SNSBoard> W = BoardWidget;
	BoardWidget.Reset();
	GetWorldTimerManager().SetTimerForNextTick([W]() {
		if (GEngine && GEngine->GameViewport && W.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
	});
	if (ANSQuestBoard* B = OpenedBoard.Get()) B->Close();
	OpenedBoard.Reset();
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	SetHudVisible(true);
	// hands back once the painting's turned back and the camera's home
	TWeakObjectPtr<ANSPlayerController> Self = this;
	FTimerHandle H;
	GetWorldTimerManager().SetTimer(H, [Self]() {
		if (!Self.IsValid() || Self->BoardWidget.IsValid() || Self->IsLaptopOpen()) return;
		if (ANSCharacter* J = Cast<ANSCharacter>(Self->GetPawn())) J->bInputLocked = false;
	}, ANSQuestBoard::CloseSecs + ANSQuestBoard::HomeBlend, false);
}

// ============================================================================================ the Underground
void ANSPlayerController::OpenGrate(ANSGrate* Grate)
{
	if (!Grate || GrateWidget.IsValid() || BoardWidget.IsValid() || LaptopWidget.IsValid() || RpsWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
	OpenedGrate = Grate;
	Grate->BeginTalk(this);
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn()))
	{
		J->bInputLocked = true;
		J->Kneel(Grate->EyesAt() + FVector(0, 0, 10.f));
	}
	if (UNSStory* S = UNSStory::Get(this)) S->bPauseToasts = true;
	SAssignNew(GrateWidget, SNSGrate).PC(this).Grate(Grate)
		.OnClose(SNSGrate::FOnClose::CreateUObject(this, &ANSPlayerController::CloseGrate));
	GEngine->GameViewport->AddViewportWidgetContent(GrateWidget.ToSharedRef(), 20);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(GrateWidget);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	SetHudVisible(false);
}

void ANSPlayerController::CloseGrate()
{
	if (!GrateWidget.IsValid()) return;
	TSharedPtr<SNSGrate> W = GrateWidget;
	GrateWidget.Reset();
	GetWorldTimerManager().SetTimerForNextTick([W]() {
		if (GEngine && GEngine->GameViewport && W.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
	});
	if (ANSGrate* G = OpenedGrate.Get()) G->EndTalk();
	OpenedGrate.Reset();
	if (UNSStory* S = UNSStory::Get(this)) S->bPauseToasts = false;
	if (ANSCharacter* J = Cast<ANSCharacter>(GetPawn())) J->StandUp();
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
	SetHudVisible(true);
	TWeakObjectPtr<ANSPlayerController> Self = this;
	FTimerHandle H;
	GetWorldTimerManager().SetTimer(H, [Self]() {
		if (!Self.IsValid() || Self->GrateWidget.IsValid() || Self->BoardWidget.IsValid() || Self->IsLaptopOpen()) return;
		if (ANSCharacter* J = Cast<ANSCharacter>(Self->GetPawn())) J->bInputLocked = false;
	}, 0.45f, false);
}

// ============================================================================================ pause menu (Dec 31)
// Esc / Start. Resume, Travel (any night, any floor, set up for a demo), Quit.
const TArray<FNSWarpSpot>& ANSPlayerController::WarpSpots()
{
	static const FString Plant = TEXT("/Game/NightShift/Maps/Lvl_Plant");
	static const FString Bank = TEXT("/Game/NightShift/Maps/Lvl_Bank");
	static const FString Street = TEXT("/Game/NightShift/Maps/Lvl_Street");
	static const FString N1 = TEXT("NIGHT ONE: THE MEAT PLANT"), N2 = TEXT("NIGHT TWO: THE BANK"), N3 = TEXT("NIGHT THREE: MAIN STREET");
	// after Gus: he's gone, the mop's yours
	static const TArray<FNSWarpSpot> Spots = {
		{ N1, TEXT("Start night one over"), TEXT("A new game: everything you've done is forgotten"), Plant, {}, true },
		{ N1, TEXT("The broom closet"), TEXT("Your closet: the laptop and the quest board"), Plant, {} },
		{ N1, TEXT("The plant floor"), TEXT("After Gus: mop in hand, three messes by the grinder"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage CleanMess min"), TEXT("ns.Equip 1"), TEXT("ns.Tp 2200 600 0"), TEXT("ns.Look 2600 -800 200") } },
		{ N1, TEXT("The seed oil refinery"), TEXT("Seed to bottle, through the hall's west wall"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage CleanMess min"), TEXT("ns.Equip 1"), TEXT("ns.Tp -250 240 0"), TEXT("ns.Look -1600 240 250") } },
		{ N1, TEXT("The Natural Flavors lab"), TEXT("The spray dryer, the still and Natural Flavor #9"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage CleanMess min"), TEXT("ns.Equip 1"), TEXT("ns.Tp 3010 1470 0"), TEXT("ns.Look 3700 2350 160") } },
		{ N1, TEXT("The promotion"), TEXT("Ms. Hatch rides the lift down with Gus's keys"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Equip 1"), TEXT("ns.Tp 1200 650 0"), TEXT("ns.Look 1200 1400 140"), TEXT("ns.Promote replay") } },
		{ N1, TEXT("Sub-level B: Arena 1"), TEXT("Work order: mop the arena while H-7 watches"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage ArenaJob min"), TEXT("ns.Equip 1"), TEXT("ns.Floor B") } },
		{ N1, TEXT("Sub-level B: a trial"), TEXT("Watch H-7 from the gallery window"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage ArenaJob min"), TEXT("ns.Equip 0"), TEXT("ns.Tp 1700 150 -1500"), TEXT("ns.Look 1600 -700 -1800"),
			  TEXT("ns.Order arena clean"), TEXT("+0.5 ns.Trial 9") } },
		{ N1, TEXT("Level 2: the offices"), TEXT("Work order #2208, Hatch's office, Personnel"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage FindCamera min"), TEXT("ns.Met underground"), TEXT("ns.Order corridor give"), TEXT("ns.Equip 1"), TEXT("ns.Floor 2") } },
		{ N1, TEXT("Level 2: Signal & Imaging"), TEXT("From the custodial closet: crawl the duct (C) or try the badge door; the camera's in the reject bin"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage FindCamera min"), TEXT("ns.Met underground"), TEXT("ns.Equip 0"), TEXT("ns.Tp 300 2650 1080"), TEXT("ns.Look 300 2910 1110") } },
		{ N1, TEXT("Photograph Mr. Plimpton"), TEXT("The camera's fixed: the end of night one"), Plant,
			{ TEXT("ns.GusGone"), TEXT("ns.Stage EquipCamera min"), TEXT("ns.Met underground"), TEXT("ns.Equip 2"), TEXT("ns.Boss 450") } },
		{ N2, TEXT("Unity Savings & Loan"), TEXT("The bank job, from the start"), Bank, {} },
		{ N3, TEXT("Main Street, 3 AM"), TEXT("Tail Chet Sterling, from the start"), Street, {} },
	};
	return Spots;
}

void ANSPlayerController::OpenPause()
{
	if (PauseWidget.IsValid() || LaptopWidget.IsValid() || BoardWidget.IsValid() || GrateWidget.IsValid() || RpsWidget.IsValid()
		|| TravelPhase != 0 || !GEngine || !GEngine->GameViewport) return;
	SAssignNew(PauseWidget, SNSPause).PC(this);
	GEngine->GameViewport->AddViewportWidgetContent(PauseWidget.ToSharedRef(), 40);
	NS::Play2D(this, TEXT("S_Laptop"), 0.5f, 0.7f);
	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(PauseWidget);
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
	SetInputMode(Mode);
	bShowMouseCursor = true;
	SetPause(true);
}

void ANSPlayerController::ClosePause()
{
	if (!PauseWidget.IsValid()) return;
	TSharedPtr<SNSPause> W = PauseWidget;
	PauseWidget.Reset();
	// (off the engine's ticker, not the world's timers: we may be inside the widget's own click handler, or paused)
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([W](float) {
		if (GEngine && GEngine->GameViewport && W.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(W.ToSharedRef());
		return false;
	}), 0.f);
	SetPause(false);
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
}

void ANSPlayerController::WarpTo(int32 Index)
{
	const TArray<FNSWarpSpot>& Spots = WarpSpots();
	UNSCarry* C = UNSCarry::Get(this);
	if (!Spots.IsValidIndex(Index) || !C) return;
	ClosePause();
	const FNSWarpSpot& S = Spots[Index];
	UE_LOG(LogNightShift, Display, TEXT("warp: to %s (%s)"), *S.Name, *S.Map);
	C->Warp(GetWorld(), S.Map, S.Name, S.Cmds, S.bFresh);
}

void ANSPlayerController::PauseTravelPage()
{
	if (PauseWidget.IsValid()) PauseWidget->ShowTravel();
}

// ============================================================================================ dev / test commands
// Used by Tools/shot.ps1 for scripted screenshots: -ExecCmds="ns.After 6 ns.Shot plant,ns.After 9 quit"
// (no commas inside a command; -ExecCmds splits on them).
static ANSPlayerController* FirstPC(UWorld* W)
{
	return W ? Cast<ANSPlayerController>(W->GetFirstPlayerController()) : nullptr;
}

static FAutoConsoleCommandWithWorldAndArgs GNsAfter(TEXT("ns.After"), TEXT("ns.After <seconds> <command...>: run a console command later"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (!W || Args.Num() < 2) return;
		const float Secs = FCString::Atof(*Args[0]);
		const FString Cmd = FString::Join(TArrayView<const FString>(Args).Slice(1, Args.Num() - 1), TEXT(" "));
		// on the engine's clock, not the level's: a scripted test keeps going after the tunnels load another level
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Cmd](float) {
			UWorld* Now = GEngine && GEngine->GameViewport ? GEngine->GameViewport->GetWorld() : nullptr;
			if (!Now) return false;
			if (APlayerController* PC = Now->GetFirstPlayerController()) PC->ConsoleCommand(Cmd, true);
			else GEngine->Exec(Now, *Cmd);
			return false;
		}), FMath::Max(0.01f, Secs));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsShot(TEXT("ns.Shot"), TEXT("ns.Shot <name>: screenshot with the UI to Saved/Screenshots"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const FString Name = Args.Num() > 0 ? Args[0] : TEXT("ns");
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Screenshots") / (Name + TEXT(".png")), true, false);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsStage(TEXT("ns.Stage"), TEXT("ns.Stage <n|name>: jump the story to a stage (ENSStage: number or name, e.g. FindCamera)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		const int64 ByName = Args[0].IsNumeric() ? INDEX_NONE : StaticEnum<ENSStage>()->GetValueByNameString(Args[0]);
		if (!Args[0].IsNumeric() && ByName == INDEX_NONE) { UE_LOG(LogNightShift, Warning, TEXT("ns.Stage: no stage called %s"), *Args[0]); return; }
		const int32 N = ByName != INDEX_NONE ? (int32)ByName : FCString::Atoi(*Args[0]);
		// "min": only forward (the pause menu's Travel never takes the story back)
		if (Args.Num() > 1 && Args[1] == TEXT("min") && (int32)S->Stage >= N) return;
		if (N >= (int32)ENSStage::CleanMess) { S->OwnedTools.Add(ENSTool::Mop); }
		if (N >= (int32)ENSStage::Promoted) { S->bGusGone = true; S->MessCleaned = S->MessTotal; }
		// past the promotion: Gus's keys, the first work order (and past that, the arena's done with)
		if (N >= (int32)ENSStage::ArenaJob)
		{
			if (!S->HasKeyRing()) S->Items.Add(TEXT("KeyRing"), 1);
			S->GiveOrder(TEXT("arena"));
			for (TActorIterator<ANSPromotion> It(W); It; ++It) It->Step = ANSPromotion::EStep::Done;
			S->Flags.Add(TEXT("hatch_office"));
		}
		if (N >= (int32)ENSStage::BackToCloset)
		{
			const int32 I = S->FindOrder(TEXT("arena"));
			if (S->Orders.IsValidIndex(I) && !S->Orders[I].bDone) S->CompleteOrder(I);
			S->Flags.Add(TEXT("trial"));
		}
		if (N >= (int32)ENSStage::EquipCamera) { S->OwnedTools.Add(ENSTool::Polaroid); }
		S->SetStage((ENSStage)N);
	}));

// ------------------------------------------------------------------------------------------------- the other floors (Dec 30)
static FAutoConsoleCommandWithWorldAndArgs GNsPromote(TEXT("ns.Promote"), TEXT("ns.Promote [done]: Ms. Hatch comes down to promote you now (done: it's happened: keys, work order)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S) return;
		S->bGusGone = true;
		S->OwnedTools.Add(ENSTool::Mop);
		if (S->Stage < ENSStage::CleanMess) S->SetStage(ENSStage::CleanMess);
		for (TActorIterator<ANSPromotion> It(W); It; ++It)
		{
			if (Args.Num() > 0 && Args[0] == TEXT("done")) It->Finish();
			else if (Args.Num() > 0 && Args[0] == TEXT("replay")) { if (It->Step == ANSPromotion::EStep::Done) It->Replay(); else It->Begin(); }
			else It->Begin();
			return;
		}
		UE_LOG(LogNightShift, Warning, TEXT("ns.Promote: no NSPromotion in this level"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLift(TEXT("ns.Lift"), TEXT("ns.Lift <B|1|2> [ride]: send the freight lift there (ride: step into it first)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSLift* L = ANSLift::Get(W ? W->GetFirstPlayerController() : nullptr);
		if (!L || Args.Num() < 1) return;
		const int32 F = L->FloorIndex(Args[0]);
		if (F == INDEX_NONE) { UE_LOG(LogNightShift, Warning, TEXT("ns.Lift: no floor %s"), *Args[0]); return; }
		if (Args.Num() > 1 && Args[1] == TEXT("ride"))
		{
			if (APawn* J = W->GetFirstPlayerController()->GetPawn())
			{
				J->SetActorLocation(L->CarCentre() + FVector(0, 0, 94.f), false, nullptr, ETeleportType::TeleportPhysics);
				J->GetController()->SetControlRotation(FRotator(0, L->GetActorRotation().Yaw + (L->FloorRear.IsValidIndex(F) && L->FloorRear[F] ? 180.f : 0.f), 0));
			}
		}
		L->Request(F);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsFloor(TEXT("ns.Floor"), TEXT("ns.Floor <B|1|2>: go to that floor's lift landing (the car's there, open)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSLift* L = ANSLift::Get(W ? W->GetFirstPlayerController() : nullptr);
		APawn* J = W && W->GetFirstPlayerController() ? W->GetFirstPlayerController()->GetPawn() : nullptr;
		if (!L || !J || Args.Num() < 1) return;
		const int32 F = L->FloorIndex(Args[0]);
		if (F == INDEX_NONE) return;
		L->Snap(F);
		const FVector P = L->LandingPoint(F, 170.f);
		J->SetActorLocation(P + FVector(0, 0, 94.f), false, nullptr, ETeleportType::TeleportPhysics);
		J->GetController()->SetControlRotation(FRotator(0, (P - L->CarCentre()).Rotation().Yaw, 0));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsOrder(TEXT("ns.Order"), TEXT("ns.Order <id> [give|clean|done]: a work order (clean: scrub all its messes)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		const FString What = Args.Num() > 1 ? Args[1] : TEXT("give");
		if (What == TEXT("give")) S->GiveOrder(Args[0]);
		else if (What == TEXT("done")) { S->GiveOrder(Args[0]); S->CompleteOrder(S->FindOrder(Args[0])); }
		else if (What == TEXT("clean"))
		{
			for (TActorIterator<ANSPoop> It(W); It; ++It) if (It->Job == Args[0]) { for (int32 k = 0; k < 20 && !It->IsClean(); ++k) It->Scrub(0.5f); }
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTorch(TEXT("ns.Torch"), TEXT("ns.Torch 1|0: the keychain flashlight on or off (gives you the key ring)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S) return;
		if (!S->HasKeyRing()) S->Items.Add(TEXT("KeyRing"), 1);
		S->bTorchOn = Args.Num() == 0 || Args[0] != TEXT("0");
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsRead(TEXT("ns.Read"), TEXT("ns.Read <clue id>|close: read it as if you'd walked up to it (E)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		if (Args[0] == TEXT("close")) { S->StopReading(); return; }
		for (TActorIterator<ANSClue> It(W); It; ++It)
		{
			if (It->ClueId != Args[0]) continue;
			S->Read(*It, It->Title, It->Body);
			if (UNSQuests* Q = W->GetSubsystem<UNSQuests>()) Q->OnRead(It->ClueId);
			return;
		}
		UE_LOG(LogNightShift, Warning, TEXT("ns.Read: no clue %s"), *Args[0]);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTrial(TEXT("ns.Trial"), TEXT("ns.Trial [secs]: the arena's countdown now (default 3 s), then the trial"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		for (TActorIterator<ANSArena> It(W); It; ++It) It->StartCountdown(Args.Num() > 0 ? FCString::Atof(*Args[0]) : 3.f);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsFlag(TEXT("ns.Flag"), TEXT("ns.Flag <name> [0]: set (or clear) a story flag (trial, ...)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		if (Args.Num() > 1 && Args[1] == TEXT("0")) S->Flags.Remove(Args[0]); else S->Flags.Add(Args[0]);
	}));


static FAutoConsoleCommandWithWorldAndArgs GNsGive(TEXT("ns.Give"), TEXT("ns.Give <item>: add an item (Mop gives and equips the mop)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (S && Args.Num() > 0) S->AddItem(FName(*Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsEquip(TEXT("ns.Equip"), TEXT("ns.Equip 0|1|2: hands, mop, polaroid (grants it)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		const ENSTool T = (ENSTool)FCString::Atoi(*Args[0]);
		S->OwnedTools.Add(T);
		S->Equip(T);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLaptop(TEXT("ns.Laptop"), TEXT("ns.Laptop <tab 0-3>|close"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		if (Args.Num() > 0 && Args[0] == TEXT("close")) PC->CloseLaptop();
		else
		{
			PC->CloseLaptop();
			PC->OpenLaptop(Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 0);
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsPhoto(TEXT("ns.Photo"), TEXT("ns.Photo: snap with the Polaroid"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->TakePhoto();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsPost(TEXT("ns.Post"), TEXT("ns.Post: post the newest photo"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (S && S->Photos.Num() > 0) S->Post(S->Photos.Num() - 1, UNSStory::Captions(S->Photos.Last().bAlien)[0]);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLook(TEXT("ns.Look"), TEXT("ns.Look x y z: turn the player's view toward a world point"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn() || Args.Num() < 3) return;
		const FVector P(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2]));
		const FVector Eye = PC->GetPawn()->GetPawnViewLocation();
		PC->SetControlRotation((P - Eye).Rotation());
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTp(TEXT("ns.Tp"), TEXT("ns.Tp x y z: move the player (feet) there"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn() || Args.Num() < 3) return;
		// (straight there: TeleportTo's encroachment check would quietly refuse a spot next to someone)
		PC->GetPawn()->SetActorLocation(FVector(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2]) + 90.f), false, nullptr, ETeleportType::TeleportPhysics);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsBoss(TEXT("ns.Boss"), TEXT("ns.Boss [dist]: stand in front of Mr. Plimpton facing him"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn()) return;
		const float D = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 400.f;
		// (Mr. Plimpton: since Dec 30 the plant has other supervisors in it too)
		ANSSupervisor* Boss = nullptr;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) if (!Boss || (It->DisplayName.Contains(TEXT("Plimpton")) && !Boss->DisplayName.Contains(TEXT("Plimpton")))) Boss = *It;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It)
		{
			if (*It != Boss) continue;
			const FVector B = It->GetActorLocation();
			const FVector P = B + It->GetActorForwardVector() * D + FVector(0, 0, 90.f);
			PC->GetPawn()->TeleportTo(P, FRotator::ZeroRotator);
			PC->SetControlRotation((B + FVector(0, 0, 110.f) - (P + FVector(0, 0, 66.f))).Rotation());
			break;
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCleanAll(TEXT("ns.CleanAll"), TEXT("ns.CleanAll: scrub the opening's messes clean (work orders' messes: ns.Order <id> clean)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		for (TActorIterator<ANSPoop> It(W); It; ++It) if (It->Job.IsEmpty()) It->Scrub(10.f);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsUse(TEXT("ns.Use"), TEXT("ns.Use 1|0: hold or release the use button (mop)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->SetUseHeld(Args.Num() > 0 && Args[0] == TEXT("1"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsReveal(TEXT("ns.Reveal"), TEXT("ns.Reveal 1|0: show everyone's true form to the eye (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const bool bOn = Args.Num() == 0 || Args[0] != TEXT("0");
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) It->SetDisguiseVisible(!bOn);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsFreeze(TEXT("ns.Freeze"), TEXT("ns.Freeze 1|0: freeze the people mid-step (for screenshots)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const bool bOn = Args.Num() == 0 || Args[0] != TEXT("0");
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) It->CustomTimeDilation = bOn ? 0.f : 1.f;
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsRps(TEXT("ns.Rps"), TEXT("ns.Rps [hand 0-2]: open rock-paper-scissors (and pick)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		PC->OpenRps();
		if (Args.Num() > 0) PC->PickRps(FCString::Atoi(*Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsScene(TEXT("ns.Scene"), TEXT("ns.Scene: skip to after rock-paper-scissors (Gus goes for the cow)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr) { S->SetStage(ENSStage::GrabMop); }
		for (TActorIterator<ANSScene> It(W); It; ++It) It->Start();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsWatch(TEXT("ns.Watch"), TEXT("ns.Watch name secs: point the camera at a person (Gus, MrPlimpton...) or the claw"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J || Args.Num() < 1) return;
		for (TActorIterator<AActor> It(W); It; ++It)
		{
			if (It->GetActorNameOrLabel().Contains(Args[0])) { J->Cinematic(*It, Args.Num() > 1 ? FCString::Atof(*Args[1]) : 3.f); break; }
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCraft(TEXT("ns.Craft"), TEXT("ns.Craft <recipe index>: craft (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (S && Args.Num() > 0) S->Craft(FCString::Atoi(*Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsClick(TEXT("ns.Click"), TEXT("ns.Click: press and release the use button"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->Click();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsE(TEXT("ns.E"), TEXT("ns.E: press interact (E) on whatever's in focus"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->PressInteract();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLineup(TEXT("ns.Lineup"), TEXT("ns.Lineup [dist] [spacing]: line the people up in front of the player (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn()) return;
		const float D = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 380.f;
		const float Sp = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 95.f;
		const FRotator Yaw(0, PC->GetControlRotation().Yaw, 0);
		const FVector Eye = PC->GetPawn()->GetActorLocation();
		const FVector Fwd = Yaw.Vector(), Right = FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y);
		TArray<ANSSupervisor*> All;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) All.Add(*It);
		for (int32 i = 0; i < All.Num(); ++i)
		{
			FVector P = Eye + Fwd * D + Right * ((i - (All.Num() - 1) * 0.5f) * Sp);
			P.Z = 0.f;
			All[i]->StandAt(P, Eye + FVector(0, 0, 60.f));
		}
	}));

static ANSQuestBoard* FirstBoard(UWorld* W)
{
	for (TActorIterator<ANSQuestBoard> It(W); It; ++It) return *It;
	return nullptr;
}

static FAutoConsoleCommandWithWorldAndArgs GNsBoard(TEXT("ns.Board"), TEXT("ns.Board [close]: turn the painting around (quest mode), or back"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		if (Args.Num() > 0 && Args[0] == TEXT("close")) PC->CloseBoard();
		else PC->OpenBoard(FirstBoard(W));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsBoardSkip(TEXT("ns.BoardSkip"), TEXT("ns.BoardSkip: finish writing and pinning now"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (ANSQuestBoard* B = FirstBoard(W)) B->SkipAhead();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCard(TEXT("ns.Card"), TEXT("ns.Card <n|id|none>: on the open board, look closer at a card (n = order it went up)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSQuestBoard* B = FirstBoard(W);
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (!B || !Q || Args.Num() < 1) return;
		if (Args[0] == TEXT("none")) { B->Select(INDEX_NONE); return; }
		const TArray<int32> P = B->PinnedCards();
		const int32 N = Args[0].IsNumeric() ? FCString::Atoi(*Args[0]) : INDEX_NONE;
		B->Select(P.IsValidIndex(N) ? P[N] : Q->FindCard(Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsHear(TEXT("ns.Hear"), TEXT("ns.Hear <conversation id>: as if you overheard all of it (mental note)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (Q && Args.Num() > 0) Q->FinishConvo(Q->FindConvo(Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTalk(TEXT("ns.Talk"), TEXT("ns.Talk <conversation id>: start it now, wherever they are"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (Q && Args.Num() > 0) Q->StartConvo(Q->FindConvo(Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsMet(TEXT("ns.Met"), TEXT("ns.Met <contact id>: as if they'd called and you'd met them already (no call)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (!Q || Args.Num() < 1 || !Q->Contacts.IsValidIndex(Q->FindContact(Args[0]))) return;
		FNSContact& K = Q->Contacts[Q->FindContact(Args[0])];
		K.bSpotted = K.bCalled = K.bMet = true;
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLearn(TEXT("ns.Learn"), TEXT("ns.Learn <card id>: know it now (a photo card gets your newest photo)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!Q || Args.Num() < 1) return;
		const int32 I = Q->FindCard(Args[0]);
		Q->Learn(I, Q->Cards.IsValidIndex(I) && Q->Cards[I].bPhoto && S ? S->Photos.Num() - 1 : -1);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCow(TEXT("ns.Cow"), TEXT("ns.Cow <ear tag> [dist]: stand in front of that cow, looking at her"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn() || Args.Num() < 1) return;
		const int32 Tag = FCString::Atoi(*Args[0]);
		const float D = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 260.f;
		for (TActorIterator<ANSCow> It(W); It; ++It)
		{
			if (It->Tag != Tag) continue;
			const FVector Head = It->Head ? It->Head->GetComponentLocation() : It->GetActorLocation() + FVector(0, 0, 120.f);
			FVector P = It->GetActorLocation() + It->GetActorForwardVector() * D;
			P.Z = 92.f;
			PC->GetPawn()->TeleportTo(P, FRotator::ZeroRotator);
			PC->SetControlRotation((Head - (P + FVector(0, 0, 66.f))).Rotation());
			break;
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsGusGone(TEXT("ns.GusGone"), TEXT("ns.GusGone: the opening's over: Gus is gone (out of the closet), the scene's done"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S) return;
		S->bGusGone = true;
		S->OwnedTools.Add(ENSTool::Mop);
		TArray<AActor*> Kill;
		for (TActorIterator<AActor> It(W); It; ++It)
		{
			if (ANSSupervisor* P = Cast<ANSSupervisor>(*It); P && P->bGus) Kill.Add(P);
			if (ANSScene* Sc = Cast<ANSScene>(*It)) Sc->Step = ENSSceneStep::Done;
		}
		for (AActor* A : Kill) A->Destroy();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsWarp(TEXT("ns.Warp"), TEXT("ns.Warp <n>: the pause menu's Travel: go to place n (0 = the broom closet...)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (ANSPlayerController* PC = FirstPC(W); PC && Args.Num() > 0) PC->WarpTo(FCString::Atoi(*Args[0]));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsPause(TEXT("ns.Pause"), TEXT("ns.Pause [travel|close]: open the pause menu (on its Travel page)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		if (Args.Num() > 0 && Args[0] == TEXT("close")) { PC->ClosePause(); return; }
		PC->OpenPause();
		if (Args.Num() > 0 && Args[0] == TEXT("travel")) PC->PauseTravelPage();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsSkipOpening(TEXT("ns.SkipOpening"), TEXT("ns.SkipOpening: count the opening (Gus) as done, for what waits on it (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr) S->bGusGone = true;
	}));

// --- the bank (stealth job)
static FAutoConsoleCommandWithWorldAndArgs GNsBank(TEXT("ns.Bank"), TEXT("ns.Bank: go to night two, the bank"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSCarry* C = UNSCarry::Get(W ? W->GetFirstPlayerController() : nullptr)) C->Go(W, TEXT("/Game/NightShift/Maps/Lvl_Bank"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsStreet(TEXT("ns.Street"), TEXT("ns.Street: go to night three, Main Street (the tail)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSCarry* C = UNSCarry::Get(W ? W->GetFirstPlayerController() : nullptr)) C->Go(W, TEXT("/Game/NightShift/Maps/Lvl_Street"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTail(TEXT("ns.Tail"), TEXT("ns.Tail <beat index|id>|evidence|state: skip the tail ahead (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSTailJob* T = ANSTailJob::GetTail(W ? W->GetFirstPlayerController() : nullptr);
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (!T || Args.Num() < 1) return;
		if (Args[0] == TEXT("evidence") && Q)
		{
			for (const FString& Id : T->Evidence) { const int32 C = Q->FindCard(Id); if (Q->Cards.IsValidIndex(C) && Q->Cards[C].State == ENSCardState::Hidden) Q->Learn(C, -1, true); }
			return;
		}
		if (Args[0] == TEXT("state"))
		{
			const APawn* P = W->GetFirstPlayerController() ? W->GetFirstPlayerController()->GetPawn() : nullptr;
			const ANSSupervisor* A = nullptr;
			for (TActorIterator<ANSSupervisor> It(W); It; ++It) if (It->Body == T->Target) A = *It;
			UE_LOG(LogNightShift, Display, TEXT("tail: step %d beat %d (%s) suspicion %.2f made %d lost %d evidence %d  you %s  him %s"), (int32)T->Step, T->Beat,
				T->Beats.IsValidIndex(T->Beat) ? *T->Beats[T->Beat].Id : TEXT("-"), T->Suspicion, T->TimesMade, T->TimesLost, T->HasEvidence() ? 1 : 0,
				P ? *P->GetActorLocation().ToCompactString() : TEXT("-"), A ? *A->GetActorLocation().ToCompactString() : TEXT("-"));
			return;
		}
		int32 B = T->FindBeat(Args[0]);
		if (B == INDEX_NONE && Args[0].IsNumeric()) B = FCString::Atoi(*Args[0]);
		if (Q && T->Step == ENSMissionStep::Briefing) Q->OnTalked(Q->FindContact(T->Contact));
		T->JumpTo(B);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsFollow(TEXT("ns.Follow"), TEXT("ns.Follow <cm>|0: walk behind whoever you're tailing at this distance, freezing when he looks back (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (ANSTailJob* T = ANSTailJob::GetTail(W ? W->GetFirstPlayerController() : nullptr)) T->AutoFollow = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 1500.f;
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsBlend(TEXT("ns.Blend"), TEXT("ns.Blend: use the nearest blend-in spot (phone booth, bench, window), or stop"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J) return;
		if (J->IsBlending()) { J->StopBlending(); return; }
		ANSBlendSpot* Best = nullptr;
		for (TActorIterator<ANSBlendSpot> It(W); It; ++It)
		{
			if (!Best || FVector::Dist(It->GetActorLocation(), J->GetActorLocation()) < FVector::Dist(Best->GetActorLocation(), J->GetActorLocation())) Best = *It;
		}
		if (Best) J->BlendIn(Best);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsLadder(TEXT("ns.Ladder"), TEXT("ns.Ladder [up|down]: climb the nearest ladder"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J) return;
		ANSLadder* Best = nullptr;
		float BestD = 1e9f;
		for (TActorIterator<ANSLadder> It(W); It; ++It)
		{
			const float D = FMath::Min(FVector::Dist(It->FootPoint(), J->GetActorLocation()), FVector::Dist(It->Top, J->GetActorLocation()));
			if (D < BestD) { BestD = D; Best = *It; }
		}
		if (!Best) return;
		const bool bUp = Args.Num() > 0 ? Args[0] == TEXT("up") : !Best->IsUp(J);
		Best->Climb(J, bUp);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsAim(TEXT("ns.Aim"), TEXT("ns.Aim 1|0: hold the Polaroid's lens up (zoomed, no flash)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->SetAimHeld(Args.Num() == 0 || Args[0] != TEXT("0"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsPlant(TEXT("ns.Plant"), TEXT("ns.Plant: back to the meat plant"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSCarry* C = UNSCarry::Get(W ? W->GetFirstPlayerController() : nullptr)) C->Go(W, TEXT("/Game/NightShift/Maps/Lvl_Plant"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTunnel(TEXT("ns.Tunnel"), TEXT("ns.Tunnel <stop id>|list|all: travel through the sewers (all = know every grate in this level)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		UNSCarry* C = UNSCarry::Get(PC);
		if (!PC || !C || Args.Num() < 1) return;
		if (Args[0] == TEXT("all"))
		{
			for (TActorIterator<ANSGrate> It(W); It; ++It) C->Visit(It->StopId, It->StopName, UNSCarry::MapOf(W));
		}
		else if (Args[0] == TEXT("list"))
		{
			for (const FNSStop& S : C->Stops) UE_LOG(LogNightShift, Display, TEXT("stop %s  %s  (%s)"), *S.Id, *S.Name, *S.Map);
		}
		else PC->TravelTo(Args[0]);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsBlind(TEXT("ns.Blind"), TEXT("ns.Blind 1|0: guards see nothing (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (ANSMission* M = ANSMission::Get(W ? W->GetFirstPlayerController() : nullptr)) M->bGuardsBlind = Args.Num() == 0 || Args[0] != TEXT("0");
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsJob(TEXT("ns.Job"), TEXT("ns.Job brief|photo|done: skip the bank job ahead (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSMission* M = ANSMission::Get(W ? W->GetFirstPlayerController() : nullptr);
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (!M || Args.Num() < 1) return;
		if (Args[0] == TEXT("brief") && Q) Q->OnTalked(Q->FindContact(M->Contact));
		else if (Args[0] == TEXT("photo")) M->OnBossPhoto();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsChase(TEXT("ns.Chase"), TEXT("ns.Chase <id>|state|stop|safe|list: start a chase now, log the running one, end it (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const UObject* Ctx = W ? W->GetFirstPlayerController() : nullptr;
		if (!Ctx) return;
		ANSChase* R = ANSChase::Running(Ctx);
		const FString A = Args.Num() > 0 ? Args[0] : TEXT("state");
		if (A == TEXT("list")) { for (TActorIterator<ANSChase> It(W); It; ++It) UE_LOG(LogNightShift, Warning, TEXT("%s"), *It->Describe()); }
		else if (A == TEXT("state")) { UE_LOG(LogNightShift, Warning, TEXT("%s"), R ? *R->Describe() : TEXT("no chase running")); }
		else if (A == TEXT("stop")) { if (R) R->Finish(false); }
		else if (A == TEXT("safe")) { if (R) R->Finish(true); }
		else if (ANSChase* C = ANSChase::Find(Ctx, A)) { C->State = ANSChase::EState::Idle; C->Begin(); }
		else { UE_LOG(LogNightShift, Warning, TEXT("ns.Chase: no chase called %s"), *A); }
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsMap(TEXT("ns.Map"), TEXT("ns.Map 1|0: hold the big map up, or put it away"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (UNSStory* S = W ? UNSStory::Get(W->GetFirstPlayerController()) : nullptr) S->bBigMap = Args.Num() == 0 || Args[0] != TEXT("0");
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsSprint(TEXT("ns.Sprint"), TEXT("ns.Sprint 1|0 [stamina]: hold sprint (and set the stamina, 0..1)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J) return;
		J->SetSprintHeld(Args.Num() == 0 || Args[0] != TEXT("0"));
		if (Args.Num() > 1) { J->Stamina = FCString::Atof(*Args[1]); J->bWinded = J->Stamina <= 0.f; }
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCrouch(TEXT("ns.Crouch"), TEXT("ns.Crouch: crouch / stand"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr) J->ToggleCrouch();
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsHide(TEXT("ns.Hide"), TEXT("ns.Hide: step into the nearest locker (or out of it)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J) return;
		ANSHideCloset* Best = nullptr;
		for (TActorIterator<ANSHideCloset> It(W); It; ++It)
		{
			if (!Best || FVector::Dist(It->GetActorLocation(), J->GetActorLocation()) < FVector::Dist(Best->GetActorLocation(), J->GetActorLocation())) Best = *It;
		}
		if (Best) Best->Interact(J);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsVent(TEXT("ns.Vent"), TEXT("ns.Vent: open/close the nearest vent"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J) return;
		ANSDuctVent* Best = nullptr;
		for (TActorIterator<ANSDuctVent> It(W); It; ++It)
		{
			if (It->bWindow) continue;
			if (!Best || FVector::Dist(It->GetActorLocation(), J->GetActorLocation()) < FVector::Dist(Best->GetActorLocation(), J->GetActorLocation())) Best = *It;
		}
		if (Best) Best->Interact(J);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsWho(TEXT("ns.Who"), TEXT("ns.Who <name> [dist] [height]: stand in front of a person (by blueprint or display name), looking at them"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn() || Args.Num() < 1) return;
		const float D = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 400.f;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It)
		{
			if (!It->Body.Equals(Args[0], ESearchCase::IgnoreCase) && !It->DisplayName.Equals(Args[0], ESearchCase::IgnoreCase)) continue;
			const FVector B = It->GetActorLocation();
			const FVector P = B + It->GetActorForwardVector() * D + FVector(0, 0, 92.f);
			PC->GetPawn()->TeleportTo(P, FRotator::ZeroRotator);
			PC->SetControlRotation((B + FVector(0, 0, It->HeadTop() * 0.6f) - (P + FVector(0, 0, 66.f))).Rotation());
			break;
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsPut(TEXT("ns.Put"), TEXT("ns.Put <name> x y: make a person stand there (facing you) until further notice"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn() || Args.Num() < 3) return;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It)
		{
			if (!It->Body.Equals(Args[0], ESearchCase::IgnoreCase) && !It->DisplayName.Equals(Args[0], ESearchCase::IgnoreCase)) continue;
			It->StandAt(FVector(FCString::Atof(*Args[1]), FCString::Atof(*Args[2]), 0.f), PC->GetPawn()->GetActorLocation());
			break;
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsSus(TEXT("ns.Sus"), TEXT("ns.Sus [label]: log each guard's suspicion (and whether you look busy, and the heat)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		const ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		FString Out = FString::Printf(TEXT("NSSUS %s busy=%d heat=%d"), Args.Num() ? *Args[0] : TEXT("-"), J && J->IsLookingBusy() ? 1 : 0, UNSCarry::HeatOf(W));
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) if (It->bGuard) Out += FString::Printf(TEXT(" %s=%.2f"), *It->DisplayName, It->Suspicion);
		UE_LOG(LogTemp, Warning, TEXT("%s"), *Out);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsWhere(TEXT("ns.Where"), TEXT("ns.Where: log where the player is (and the story stage)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		const UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!PC || !PC->GetPawn()) return;
		const FString Tag = Args.Num() > 0 ? Args[0] : FString();
		UE_LOG(LogNightShift, Display, TEXT("where %s player %s stage %s"), *Tag, *PC->GetPawn()->GetActorLocation().ToCompactString(),
			S ? *StaticEnum<ENSStage>()->GetNameStringByValue((int64)S->Stage) : TEXT("?"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTrack(TEXT("ns.Track"), TEXT("ns.Track <name> <secs> [every]: log a person's position every so often (default 0.25 s) for a while"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (!W || Args.Num() < 2) return;
		ANSSupervisor* Who = nullptr;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It)
		{
			if (It->Body.Equals(Args[0], ESearchCase::IgnoreCase) || It->DisplayName.Equals(Args[0], ESearchCase::IgnoreCase)) { Who = *It; break; }
		}
		if (!Who) { UE_LOG(LogNightShift, Warning, TEXT("ns.Track: nobody called %s"), *Args[0]); return; }
		TWeakObjectPtr<ANSSupervisor> Weak = Who;
		const FString Name = Args[0];
		const double Until = FPlatformTime::Seconds() + FCString::Atof(*Args[1]);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Weak, Name, Until](float) {
			if (!Weak.IsValid() || FPlatformTime::Seconds() > Until) return false;
			UE_LOG(LogNightShift, Display, TEXT("track %s %.0f %.0f %.0f"), *Name, Weak->GetActorLocation().X, Weak->GetActorLocation().Y, Weak->GetActorRotation().Yaw);
			return true;
		}), Args.Num() > 2 ? FCString::Atof(*Args[2]) : 0.25f);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsWalk(TEXT("ns.Walk"), TEXT("ns.Walk <secs> [forward] [right]: walk along the view for a while (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		ANSCharacter* J = PC ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr;
		if (!J || Args.Num() < 1) return;
		J->ScriptWalk(FCString::Atof(*Args[0]), Args.Num() > 1 ? FCString::Atof(*Args[1]) : 1.f, Args.Num() > 2 ? FCString::Atof(*Args[2]) : 0.f);
	}));

static TArray<ANSGrate*> Grates(UWorld* W)
{
	TArray<ANSGrate*> Out;
	for (TActorIterator<ANSGrate> It(W); It; ++It) Out.Add(*It);
	Out.Sort([](const ANSGrate& A, const ANSGrate& B) { return A.GetActorLocation().X < B.GetActorLocation().X; });
	return Out;
}

static FAutoConsoleCommandWithWorldAndArgs GNsGrate(TEXT("ns.Grate"), TEXT("ns.Grate <n> [dist] [yaw]: stand near sewer grate n (0 = westmost) looking down at it"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		const TArray<ANSGrate*> G = Grates(W);
		const int32 N = Args.Num() > 0 ? FCString::Atoi(*Args[0]) : 0;
		if (!PC || !PC->GetPawn() || !G.IsValidIndex(N)) return;
		const float D = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 170.f;
		const float Yaw = Args.Num() > 2 ? FCString::Atof(*Args[2]) : 0.f;
		const FVector At = G[N]->GetActorLocation();
		const FVector P = At + FRotator(0, Yaw, 0).Vector() * D + FVector(0, 0, 92.f);
		PC->GetPawn()->TeleportTo(P, FRotator::ZeroRotator);
		PC->SetControlRotation((At - (P + FVector(0, 0, 66.f))).Rotation());
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsSewer(TEXT("ns.Sewer"), TEXT("ns.Sewer open|next|pass <card id>|close|spot: talk to the Underground at the nearest grate (testing)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
		if (!PC || !Q || Args.Num() < 1) return;
		if (Args[0] == TEXT("open"))
		{
			ANSGrate* Best = nullptr;
			for (ANSGrate* G : Grates(W))
			{
				if (!Best || (PC->GetPawn() && FVector::Dist(G->GetActorLocation(), PC->GetPawn()->GetActorLocation()) < FVector::Dist(Best->GetActorLocation(), PC->GetPawn()->GetActorLocation()))) Best = G;
			}
			PC->OpenGrate(Best);
		}
		else if (Args[0] == TEXT("next")) { if (PC->GetGrateWidget().IsValid()) PC->GetGrateWidget()->Next(); }
		else if (Args[0] == TEXT("pass") && Args.Num() > 1) { if (PC->GetGrateWidget().IsValid()) PC->GetGrateWidget()->PassCard(Q->FindCard(Args[1])); }
		else if (Args[0] == TEXT("close")) PC->CloseGrate();
		else if (Args[0] == TEXT("tunnels")) { if (PC->GetGrateWidget().IsValid()) PC->GetGrateWidget()->OpenTunnels(); }
		else if (Args[0] == TEXT("spot")) Q->OnSeen(Q->Contacts.Num() > 0 ? 0 : INDEX_NONE);
	}));

// ============================================================================================ model studio
// For checking the blueprint people (Tools/people): spawn them in any level, walk them on the spot, look from anywhere.
// -ExecCmds splits on commas, so lists use '+'.
void ANSPlayerController::SetHudVisible(bool bOn)
{
	if (HudWidget.IsValid()) StaticCastSharedPtr<SWidget>(HudWidget)->SetVisibility(bOn ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
}

static FAutoConsoleCommandWithWorldAndArgs GNsHud(TEXT("ns.Hud"), TEXT("ns.Hud 0|1: hide or show the HUD"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (ANSPlayerController* PC = FirstPC(W)) PC->SetHudVisible(Args.Num() == 0 || Args[0] != TEXT("0"));
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsStudio(TEXT("ns.Studio"), TEXT("ns.Studio [A+B+C|all] [spacing] [0 people|1 true forms|2 both rows] [dist]: spawn blueprint people in a row in front of the player"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn()) return;
		const FString Dir = FPaths::ProjectDir() / TEXT("Art/rig");
		TArray<FString> Names;
		if (Args.Num() > 0 && Args[0] != TEXT("all")) Args[0].ParseIntoArray(Names, TEXT("+"));
		else
		{
			TArray<FString> Files;
			IFileManager::Get().FindFiles(Files, *(Dir / TEXT("*.nsm")), true, false);
			for (const FString& F : Files) if (!F.Contains(TEXT("_Alien"))) Names.Add(FPaths::GetBaseFilename(F));
			Names.Sort();
		}
		const float Sp = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 110.f;
		const int32 Mode = Args.Num() > 2 ? FCString::Atoi(*Args[2]) : 0;
		const float Dist = Args.Num() > 3 ? FCString::Atof(*Args[3]) : 420.f;
		const FRotator Yaw(0, PC->GetControlRotation().Yaw, 0);
		const FVector Eye = PC->GetPawn()->GetActorLocation();
		const FVector Fwd = Yaw.Vector(), Right = FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y);
		for (int32 i = 0; i < Names.Num(); ++i)
			for (int32 Pass = 0; Pass < (Mode == 2 ? 2 : 1); ++Pass)
			{
				const bool bTrue = Mode == 1 || Pass == 1;
				const bool bHasAlien = FPaths::FileExists(Dir / (Names[i] + TEXT("_Alien.nsm")));
				if (bTrue && !bHasAlien) continue;
				FVector P = Eye + Fwd * (Dist + Pass * 190.f) + Right * ((i - (Names.Num() - 1) * 0.5f) * Sp);
				P.Z = 0.f;
				const FTransform X(FRotator(0, Yaw.Yaw + 180.f, 0), P);
				ANSSupervisor* A = W->SpawnActorDeferred<ANSSupervisor>(ANSSupervisor::StaticClass(), X);
				if (!A) continue;
				A->Body = Names[i];
				A->Alien = bHasAlien ? Names[i] + TEXT("_Alien") : FString();
				A->bHuman = !bHasAlien;
				A->bBoss = false;
				A->DisplayName = Names[i];
				A->FinishSpawning(X);
				A->StandAt(P, FVector(Eye.X, Eye.Y, 0.f));
				if (bTrue) A->SetDisguiseVisible(false);
			}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsTreadmill(TEXT("ns.Treadmill"), TEXT("ns.Treadmill <cm/s>: everyone walks on the spot at that speed (0 stands, -1 back to normal)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const float S = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 150.f;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) It->SetTreadmill(S);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsFace(TEXT("ns.Face"), TEXT("ns.Face <degrees>: turn everyone by this much from facing the player (90 = their left side to the camera)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		const float Turn = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 0.f;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) It->SetActorRotation(FRotator(0, PC->GetControlRotation().Yaw + 180.f + Turn, 0));
	}));

static TWeakObjectPtr<ACameraActor> GStudioCam;
static void StudioCam(UWorld* W, const FVector& Pos, const FRotator& Rot, float Fov)
{
	ANSPlayerController* PC = FirstPC(W);
	if (!PC) return;
	if (!GStudioCam.IsValid()) GStudioCam = W->SpawnActor<ACameraActor>(ACameraActor::StaticClass(), FTransform(Rot, Pos));
	if (!GStudioCam.IsValid()) return;
	GStudioCam->SetActorLocationAndRotation(Pos, Rot);
	if (UCameraComponent* C = GStudioCam->GetCameraComponent())
	{
		C->SetFieldOfView(Fov);
		C->bConstrainAspectRatio = false;
	}
	PC->SetViewTarget(GStudioCam.Get());
}

static FAutoConsoleCommandWithWorldAndArgs GNsCam(TEXT("ns.Cam"), TEXT("ns.Cam x y z yaw pitch [fov] | ns.Cam off: a free camera for screenshots"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC) return;
		if (Args.Num() < 5) { PC->SetViewTarget(PC->GetPawn()); return; }
		StudioCam(W, FVector(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2])),
			FRotator(FCString::Atof(*Args[4]), FCString::Atof(*Args[3]), 0.f), Args.Num() > 5 ? FCString::Atof(*Args[5]) : 40.f);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCamOn(TEXT("ns.CamOn"), TEXT("ns.CamOn <name|index> <dist> <angle> <height> [fov] [look height]: camera on one person; angle 0 = from their front, 90 = from their left"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (Args.Num() < 4) return;
		TArray<ANSSupervisor*> All;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) All.Add(*It);
		ANSSupervisor* Who = nullptr;
		if (Args[0].IsNumeric()) Who = All.IsValidIndex(FCString::Atoi(*Args[0])) ? All[FCString::Atoi(*Args[0])] : nullptr;
		else for (ANSSupervisor* A : All) if (A->Body.Equals(Args[0], ESearchCase::IgnoreCase)) { Who = A; break; }
		if (!Who) return;
		const float Dist = FCString::Atof(*Args[1]), Ang = FCString::Atof(*Args[2]), H = FCString::Atof(*Args[3]);
		const float Fov = Args.Num() > 4 ? FCString::Atof(*Args[4]) : 30.f;
		const float LookH = Args.Num() > 5 ? FCString::Atof(*Args[5]) : Who->HeadTop() * 0.52f;
		const FVector Base = Who->GetActorLocation();
		// UE yaw turns clockwise seen from above: the person's left is yaw - 90
		const FVector Pos = Base + FRotator(0, Who->GetActorRotation().Yaw - Ang, 0).Vector() * Dist + FVector(0, 0, H);
		const FVector Aim = Base + FVector(0, 0, LookH);
		StudioCam(W, Pos, (Aim - Pos).Rotation(), Fov);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCamFace(TEXT("ns.CamFace"), TEXT("ns.CamFace <name|index> [dist] [angle] [fov]: camera on one person's face"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (Args.Num() < 1) return;
		TArray<ANSSupervisor*> All;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It) All.Add(*It);
		ANSSupervisor* Who = nullptr;
		if (Args[0].IsNumeric()) Who = All.IsValidIndex(FCString::Atoi(*Args[0])) ? All[FCString::Atoi(*Args[0])] : nullptr;
		else for (ANSSupervisor* A : All) if (A->Body.Equals(Args[0], ESearchCase::IgnoreCase)) { Who = A; break; }
		if (!Who) return;
		const float Dist = Args.Num() > 1 ? FCString::Atof(*Args[1]) : 240.f;
		const float Ang = Args.Num() > 2 ? FCString::Atof(*Args[2]) : 20.f;
		const float Fov = Args.Num() > 3 ? FCString::Atof(*Args[3]) : 30.f;
		const float FaceZ = Who->HeadTop() * 0.84f;                    // the big heads are about a third of the height
		const FVector Base = Who->GetActorLocation();
		const FVector Pos = Base + FRotator(0, Who->GetActorRotation().Yaw - Ang, 0).Vector() * Dist + FVector(0, 0, FaceZ + 6.f);
		StudioCam(W, Pos, (Base + FVector(0, 0, FaceZ) - Pos).Rotation(), Fov);
	}));
