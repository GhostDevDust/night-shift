#include "NSPlayerController.h"
#include "NSUI.h"
#include "NSStory.h"
#include "NSCharacter.h"
#include "NSPlant.h"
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
	if (!IsLocalController() || !GEngine || !GEngine->GameViewport) return;
	SAssignNew(HudWidget, SNSHud).PC(this);
	GEngine->GameViewport->AddViewportWidgetContent(HudWidget.ToSharedRef(), 10);
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
}

void ANSPlayerController::EndPlay(const EEndPlayReason::Type Why)
{
	if (GEngine && GEngine->GameViewport)
	{
		if (HudWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(HudWidget.ToSharedRef());
		if (LaptopWidget.IsValid()) GEngine->GameViewport->RemoveViewportWidgetContent(LaptopWidget.ToSharedRef());
	}
	HudWidget.Reset();
	LaptopWidget.Reset();
	Super::EndPlay(Why);
}

void ANSPlayerController::OpenLaptop(int32 Tab)
{
	if (LaptopWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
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
	if (RpsWidget.IsValid() || LaptopWidget.IsValid() || !GEngine || !GEngine->GameViewport) return;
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
		FTimerHandle H;
		TWeakObjectPtr<UWorld> WW = W;
		W->GetTimerManager().SetTimer(H, [WW, Cmd]() {
			if (!WW.IsValid()) return;
			if (APlayerController* PC = WW->GetFirstPlayerController()) PC->ConsoleCommand(Cmd, true);
			else GEngine->Exec(WW.Get(), *Cmd);
		}, FMath::Max(0.01f, Secs), false);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsShot(TEXT("ns.Shot"), TEXT("ns.Shot <name>: screenshot with the UI to Saved/Screenshots"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		const FString Name = Args.Num() > 0 ? Args[0] : TEXT("ns");
		FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("Screenshots") / (Name + TEXT(".png")), true, false);
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsStage(TEXT("ns.Stage"), TEXT("ns.Stage <n>: jump the story to a stage"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
		if (!S || Args.Num() < 1) return;
		const int32 N = FCString::Atoi(*Args[0]);
		if (N >= (int32)ENSStage::CleanMess) { S->OwnedTools.Add(ENSTool::Mop); }
		if (N >= (int32)ENSStage::EquipCamera) { S->OwnedTools.Add(ENSTool::Polaroid); }
		S->SetStage((ENSStage)N);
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
		PC->GetPawn()->TeleportTo(FVector(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2]) + 90.f), PC->GetControlRotation());
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsBoss(TEXT("ns.Boss"), TEXT("ns.Boss [dist]: stand in front of Mr. Plimpton facing him"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		ANSPlayerController* PC = FirstPC(W);
		if (!PC || !PC->GetPawn()) return;
		const float D = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 400.f;
		for (TActorIterator<ANSSupervisor> It(W); It; ++It)
		{
			const FVector B = It->GetActorLocation();
			const FVector P = B + It->GetActorForwardVector() * D + FVector(0, 0, 90.f);
			PC->GetPawn()->TeleportTo(P, FRotator::ZeroRotator);
			PC->SetControlRotation((B + FVector(0, 0, 110.f) - (P + FVector(0, 0, 66.f))).Rotation());
			break;
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs GNsCleanAll(TEXT("ns.CleanAll"), TEXT("ns.CleanAll: scrub every mess clean"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		for (TActorIterator<ANSPoop> It(W); It; ++It) It->Scrub(10.f);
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
