#include "NSStealth.h"
#include "NSChase.h"
#include "NSGrate.h"
#include "NSAssets.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "NSQuests.h"
#include "NSStory.h"
#include "NSCarry.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"


// ============================================================================================ zone
ANSZone::ANSZone()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

bool ANSZone::Contains(const FVector& P) const
{
	const FVector L = GetActorTransform().InverseTransformPositionNoScale(P);
	return FMath::Abs(L.X) <= Extent.X && FMath::Abs(L.Y) <= Extent.Y && FMath::Abs(L.Z) <= Extent.Z;
}

// ============================================================================================ locker
ANSHideCloset::ANSHideCloset()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(RootComponent);
	DoorBlock = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorBlock"));
	DoorBlock->SetupAttachment(RootComponent);
	Sign = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Sign"));
	Sign->SetupAttachment(Hinge);
}

void ANSHideCloset::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	DoorBlock->SetStaticMesh(NS::Shape(TEXT("Cube")));
	DoorBlock->SetRelativeLocation(FVector(Depth * 0.5f - 2.f, 0, Height * 0.5f));
	DoorBlock->SetRelativeScale3D(FVector(4.f, Width - 6.f, Height - 8.f) / 100.f);
	DoorBlock->SetHiddenInGame(true);
	DoorBlock->SetCollisionProfileName(TEXT("BlockAll"));
	Hinge->SetRelativeLocation(FVector(Depth * 0.5f, -Width * 0.5f + 2.f, 0));
}

void ANSHideCloset::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	Build();
}

void ANSHideCloset::Build()
{
	if (bBuilt) return;
	bBuilt = true;
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	UMaterialInterface* Body = NS::Flat(this, Color, 0.55f);
	UMaterialInterface* Dark = NS::Flat(this, Color * 0.25f, 0.8f);
	UMaterialInterface* Door = NS::Flat(this, Color * 1.12f, 0.5f);
	const float W = Width, D = Depth, H = Height, T = 3.f;
	auto Box = [&](const TCHAR* N, USceneComponent* P, FVector At, FVector Cm, UMaterialInterface* M, bool bCollide) {
		UStaticMeshComponent* C = NS::Part(this, P, N, Cube, At, FRotator::ZeroRotator, Cm / 100.f);
		C->SetMaterial(0, M);
		if (!bCollide) NoCollide(C);
		return C;
	};
	// the cabinet: back, sides, top, a plinth; dark inside
	Box(TEXT("Back"), RootComponent, FVector(-D * 0.5f + T * 0.5f, 0, H * 0.5f), FVector(T, W, H), Body, true);
	Box(TEXT("BackIn"), RootComponent, FVector(-D * 0.5f + T + 0.3f, 0, H * 0.5f), FVector(0.5f, W - T * 2.f, H - 10.f), Dark, false);
	Box(TEXT("SideL"), RootComponent, FVector(0, -W * 0.5f + T * 0.5f, H * 0.5f), FVector(D, T, H), Body, true);
	Box(TEXT("SideR"), RootComponent, FVector(0, W * 0.5f - T * 0.5f, H * 0.5f), FVector(D, T, H), Body, true);
	Box(TEXT("Top"), RootComponent, FVector(0, 0, H - T * 0.5f), FVector(D, W, T), Body, true);
	Box(TEXT("Plinth"), RootComponent, FVector(0, 0, 2.f), FVector(D, W, 4.f), Dark, true);
	// the louvered door, hinged on its left edge: stiles, rails, and slats tipped down so you can peek out
	const float DW = W - 4.f;
	Box(TEXT("StileA"), Hinge, FVector(0, 3.f, H * 0.5f), FVector(T, 6.f, H - 6.f), Door, false);
	Box(TEXT("StileB"), Hinge, FVector(0, DW - 3.f, H * 0.5f), FVector(T, 6.f, H - 6.f), Door, false);
	Box(TEXT("RailTop"), Hinge, FVector(0, DW * 0.5f, H - 14.f), FVector(T, DW, 18.f), Door, false);
	Box(TEXT("RailMid"), Hinge, FVector(0, DW * 0.5f, H * 0.47f), FVector(T, DW, 10.f), Door, false);
	Box(TEXT("RailLow"), Hinge, FVector(0, DW * 0.5f, 12.f), FVector(T, DW, 20.f), Door, false);
	int32 k = 0;
	for (float Z = 28.f; Z < H - 28.f; Z += 9.f)
	{
		if (FMath::Abs(Z - H * 0.47f) < 8.f) continue;
		UStaticMeshComponent* S = NS::Part(this, Hinge, *FString::Printf(TEXT("Slat%d"), k++), Cube, FVector(0, DW * 0.5f, Z), FRotator(-38.f, 0, 0), FVector(1.8f, DW - 12.f, 5.f) / 100.f);
		S->SetMaterial(0, Door);
		NoCollide(S);
	}
	UStaticMeshComponent* Knob = NS::Part(this, Hinge, TEXT("Knob"), NS::Shape(TEXT("Sphere")), FVector(2.5f, DW - 10.f, H * 0.47f), FRotator::ZeroRotator, FVector(0.04f));
	Knob->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("C99A3E")), 0.3f));
	NoCollide(Knob);
	Sign->SetText(FText::FromString(Label));
	Sign->SetHorizontalAlignment(EHTA_Center);
	Sign->SetVerticalAlignment(EVRTA_TextCenter);
	Sign->SetWorldSize(7.f);
	Sign->SetTextRenderColor(FColor(245, 240, 225));
	Sign->SetRelativeLocation(FVector(1.8f, DW * 0.5f, H - 14.f));
}

FVector ANSHideCloset::InsidePoint() const
{
	return GetActorTransform().TransformPosition(FVector(-6.f, 0, 92.f));
}

FVector ANSHideCloset::OutsidePoint() const
{
	return GetActorTransform().TransformPosition(FVector(Depth * 0.5f + 60.f, 0, 92.f));
}

FText ANSHideCloset::GetPrompt(ANSCharacter* By) const
{
	return bInside ? NSLOCTEXT("NS", "LockerOut", "Step out") : NSLOCTEXT("NS", "LockerIn", "Hide in the locker");
}

void ANSHideCloset::Interact(ANSCharacter* By)
{
	if (!By) return;
	if (bInside) Leave(By);
	else Enter(By);
}

void ANSHideCloset::Enter(ANSCharacter* By)
{
	if (bInside || !By) return;
	bInside = true;
	OpenT = 0.45f;
	if (By->bIsCrouched) By->UnCrouch();
	By->SetActorLocation(InsidePoint(), false, nullptr, ETeleportType::TeleportPhysics);
	if (AController* C = By->GetController()) C->SetControlRotation(FRotator(-4.f, GetActorRotation().Yaw, 0));
	By->HideIn(this);
	NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.35f, 1.9f, 1200.f);
}

void ANSHideCloset::Leave(ANSCharacter* By)
{
	if (!bInside) return;
	bInside = false;
	OpenT = 0.5f;
	if (By)
	{
		By->SetActorLocation(OutsidePoint(), false, nullptr, ETeleportType::TeleportPhysics);
		By->LeaveHide();
	}
	NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.35f, 1.7f, 1200.f);
}

void ANSHideCloset::Tick(float Dt)
{
	Super::Tick(Dt);
	OpenT = FMath::Max(0.f, OpenT - Dt);
	Open = FMath::FInterpTo(Open, OpenT > 0.f ? 1.f : 0.f, Dt, OpenT > 0.f ? 14.f : 7.f);
	Hinge->SetRelativeRotation(FRotator(0, -95.f * NS::Smooth(Open), 0));
	DoorBlock->SetCollisionEnabled(Open < 0.1f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

// ============================================================================================ vents
ANSDuctVent::ANSDuctVent()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(RootComponent);
	Blocker = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Blocker"));
	Blocker->SetupAttachment(RootComponent);
}

void ANSDuctVent::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	Hinge->SetRelativeLocation(FVector(1.f, 0, Height));
	// stops bodies, not eyes, flashes or cameras: you can see and shoot through a grille
	Blocker->SetStaticMesh(NS::Shape(TEXT("Cube")));
	Blocker->SetRelativeLocation(FVector(0, 0, Height * 0.5f));
	Blocker->SetRelativeScale3D(FVector(6.f, Width, Height) / 100.f);
	Blocker->SetHiddenInGame(true);
	Blocker->SetCollisionProfileName(TEXT("BlockAll"));
	Blocker->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Blocker->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
}

void ANSDuctVent::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	Build();
}

void ANSDuctVent::Build()
{
	if (bBuilt) return;
	bBuilt = true;
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	UMaterialInterface* Steel = NS::Flat(this, NS::Hex(TEXT("8A949C")), 0.4f);
	auto Box = [&](const TCHAR* N, FVector At, FVector Cm, FRotator R = FRotator::ZeroRotator) {
		UStaticMeshComponent* C = NS::Part(this, Hinge, N, Cube, At, R, Cm / 100.f);
		C->SetMaterial(0, Steel);
		NoCollide(C);
		C->SetCastShadow(true);
	};
	// a frame and horizontal louvres, hanging from the hinge along the top edge
	const float W = Width, H = Height;
	Box(TEXT("FrameT"), FVector(0, 0, -2.5f), FVector(2.5f, W, 5.f));
	Box(TEXT("FrameB"), FVector(0, 0, -H + 2.5f), FVector(2.5f, W, 5.f));
	Box(TEXT("FrameL"), FVector(0, -W * 0.5f + 2.5f, -H * 0.5f), FVector(2.5f, 5.f, H));
	Box(TEXT("FrameR"), FVector(0, W * 0.5f - 2.5f, -H * 0.5f), FVector(2.5f, 5.f, H));
	int32 k = 0;
	if (bWindow)
	{
		// a register you can see straight through: thin upright bars
		for (float Y = -W * 0.5f + 11.f; Y < W * 0.5f - 6.f; Y += 9.f)
		{
			Box(*FString::Printf(TEXT("Bar%d"), k++), FVector(0, Y, -H * 0.5f), FVector(1.6f, 1.6f, H - 6.f));
		}
	}
	else
	{
		for (float Z = -12.f; Z > -H + 8.f; Z -= 8.f)
		{
			Box(*FString::Printf(TEXT("Louvre%d"), k++), FVector(0, 0, Z), FVector(1.4f, W - 8.f, 3.6f), FRotator(-30.f, 0, 0));
		}
	}
}

FText ANSDuctVent::GetPrompt(ANSCharacter* By) const
{
	if (!bOpen) return NSLOCTEXT("NS", "VentOpen", "Open the vent");
	if (By && !By->bIsCrouched) return NSLOCTEXT("NS", "VentCrouch", "Crouch (C) to crawl in   ·   E: close it");
	return NSLOCTEXT("NS", "VentClose", "Close the vent");
}

bool ANSDuctVent::CanInteract(ANSCharacter* By) const
{
	return !bWindow;
}

void ANSDuctVent::Interact(ANSCharacter* By)
{
	if (bWindow) return;
	bOpen = !bOpen;
	Blocker->SetCollisionEnabled(bOpen ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.45f, bOpen ? 1.5f : 1.8f, 1500.f);
}

void ANSDuctVent::Tick(float Dt)
{
	Super::Tick(Dt);
	Swing = FMath::FInterpTo(Swing, bOpen ? 1.f : 0.f, Dt, 8.f);
	// swings up and out into the room
	Hinge->SetRelativeRotation(FRotator(82.f * NS::Smooth(Swing), 0, 0));
}

// ============================================================================================ the job
ANSMission::ANSMission()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

ANSMission* ANSMission::Get(const UObject* Ctx)
{
	static TWeakObjectPtr<ANSMission> Cached;
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	if (!W) return nullptr;
	if (Cached.IsValid() && Cached->GetWorld() == W) return Cached.Get();
	Cached.Reset();
	for (TActorIterator<ANSMission> It(W); It; ++It) { Cached = *It; break; }
	return Cached.Get();
}

void ANSMission::BeginPlay()
{
	Super::BeginPlay();
	for (TActorIterator<ANSZone> It(GetWorld()); It; ++It) Zones.Add(*It);
	// been here before (through the tunnels): carry on from there, no fresh start
	if (const UNSCarry* C = UNSCarry::Get(this))
	{
		if (const UNSCarry::FJob* J = C->Jobs.Find(Title))
		{
			Step = (ENSMissionStep)J->Step;
			TimesCaught = J->Caught;
			bHavePhoto = J->bPhoto;
			Elapsed = J->Elapsed;
			if (UNSStory* S = UNSStory::Get(this)) { S->OwnedTools.Add(ENSTool::Mop); S->OwnedTools.Add(ENSTool::Polaroid); S->bGusGone = true; }
			return;
		}
	}
	StartJob();
	UNSQuests* Q = UNSQuests::Get(this);
	// night two starts after night one: the Underground's first call (Gus, the closet drain) has been and gone
	if (Q) for (FNSContact& K : Q->Contacts) if (K.Call.Num() > 0) K.bCalled = true;
	SetStep(Q && Q->FindContact(Contact) != INDEX_NONE ? ENSMissionStep::Briefing : ENSMissionStep::GetIn);
}

void ANSMission::StartJob()
{
	if (UNSStory* S = UNSStory::Get(this))
	{
		// night two: you've got your mop and the Polaroid already
		S->OwnedTools.Add(ENSTool::Mop);
		S->OwnedTools.Add(ENSTool::Polaroid);
		S->Equip(ENSTool::Mop);
		S->bGusGone = true;
		S->Toast(TEXT("Night two. Unity Savings & Loan."), FLinearColor(1.f, .85f, .3f), 5.f);
	}
}

const TCHAR* ANSMission::CaughtLine() const
{
	static const TCHAR* Lines[] = { TEXT("HEY! You! Restricted area!"), TEXT("Gotcha. Custodian, this area is OFF LIMITS."), TEXT("Freeze! ...oh. The janitor.") };
	return Lines[FMath::RandRange(0, 2)];
}

bool ANSMission::IsTrespassing(const FVector& P) const
{
	for (const TWeakObjectPtr<ANSZone>& Z : Zones)
	{
		if (Z.IsValid() && Z->Kind == ENSZoneKind::Restricted && Z->Contains(P)) return true;
	}
	return false;
}

bool ANSMission::IsInDuct(const FVector& P) const
{
	for (const TWeakObjectPtr<ANSZone>& Z : Zones)
	{
		if (Z.IsValid() && Z->Kind == ENSZoneKind::Duct && Z->Contains(P)) return true;
	}
	return false;
}

bool ANSMission::CanBeSeen(const ANSCharacter* J) const
{
	return J && !bGuardsBlind && CaughtT < 0.f && Step != ENSMissionStep::Done && IsTrespassing(J->GetActorLocation()) && !J->IsHiddenFromGuards();
}

void ANSMission::SetStep(ENSMissionStep S)
{
	Step = S;
	UNSStory* St = UNSStory::Get(this);
	if (!St) return;
	switch (S)
	{
	case ENSMissionStep::GetIn:
		St->Toast(TEXT("The STAFF ONLY wing: they see you back there, you're done."), FLinearColor(1.f, .85f, .3f), 5.f);
		break;
	case ENSMissionStep::Escape:
		St->Toast(TEXT("GOT HIM. Now get back to the janitor's closet. Don't get caught with it."), FLinearColor(.7f, 1.f, .6f), 6.f);
		NS::Play2D(this, TEXT("S_Sparkle"), 0.6f, 1.1f);
		if (!EscapeChase.IsEmpty()) ANSChase::Start(this, EscapeChase);
		break;
	case ENSMissionStep::Done:
	{
		St->EndTitle = Title + TEXT(": DONE");
		if (TimesCaught == 0) UNSCarry::AddHeat(this, -1); // (a clean job: they lose interest a little)
		St->EndLine = FString::Printf(TEXT("%s, on film.   Caught %d time%s   ·   %d:%02d   ·   Heat %d/5"), *BossName, TimesCaught, TimesCaught == 1 ? TEXT("") : TEXT("s"),
			FMath::FloorToInt(Elapsed) / 60, FMath::FloorToInt(Elapsed) % 60, UNSCarry::HeatOf(this));
		St->EndT = 0.f;
		St->FollowerAccum += 25.f;
		NS::Play2D(this, TEXT("S_Sparkle"), 0.7f, 0.9f);
		break;
	}
	default: break;
	}
}

bool ANSMission::MapTarget(const FVector& From, FVector& Out) const
{
	auto Nearest = [&](TFunctionRef<bool(AActor*)> Pred) -> bool {
		float Best = FLT_MAX;
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (!Pred(*It)) continue;
			const float D = FVector::Dist2D(From, It->GetActorLocation());
			if (D < Best) { Best = D; Out = It->GetActorLocation(); }
		}
		return Best < FLT_MAX;
	};
	switch (Step)
	{
	case ENSMissionStep::Briefing: return Nearest([](AActor* A) { return A->IsA<ANSGrate>(); });
	case ENSMissionStep::GetIn:
		return Nearest([](AActor* A) { const ANSSupervisor* P = Cast<ANSSupervisor>(A); return P && P->bBoss; });
	case ENSMissionStep::Escape:
	{
		Out = Checkpoint;
		float Best = FVector::Dist2D(From, Checkpoint);
		for (const FVector& E : ExtraExits) if (FVector::Dist2D(From, E) < Best) { Best = FVector::Dist2D(From, E); Out = E; }
		return true;
	}
	default: return false;
	}
}

void ANSMission::OnChaseDone(ANSChase* C, bool bSafe)
{
	// out through one of the other exits (the bank's loading-dock drain): the Underground pull you down
	if (!bSafe || !C || !C->bGotAway || Step != ENSMissionStep::Escape) return;
	if (UNSStory* S = UNSStory::Get(this))
	{
		S->Toast(TEXT("Hands come up through the grate. \"Down here! QUICK!\" ...the lid clangs shut over you."), FLinearColor(.6f, 1.f, .6f), 6.f);
	}
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0))) { J->Crouch(); J->bInputLocked = true; }
	SetStep(ENSMissionStep::Done);
}

FString ANSMission::Objective() const
{
	switch (Step)
	{
	case ENSMissionStep::Briefing: return TEXT("Talk to the eyes in the drain grate (E)");
	case ENSMissionStep::GetIn: return FString::Printf(TEXT("Sneak into the STAFF ONLY wing and photograph %s"), *BossName);
	case ENSMissionStep::Escape: return ExtraExits.Num() > 0 ? TEXT("Get out: back to the janitor's closet, or the drain in the loading dock") : TEXT("Get back to the janitor's closet without being caught");
	default: return TEXT("The Underground has his picture.");
	}
}

void ANSMission::Caught(ANSSupervisor* By)
{
	if (CaughtT >= 0.f || Step == ENSMissionStep::Done) return;
	CaughtT = 0.f;
	CaughtBy = By;
	++TimesCaught;
	UNSCarry::AddHeat(this, 1, UNSStory::Get(this));
	if (By) By->Say(CaughtLine(), 3.f);
	NS::Play2D(this, TEXT("S_Boop"), 0.8f, 0.6f);
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0))) J->bInputLocked = true;
}

void ANSMission::SendBack()
{
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	UNSStory* S = UNSStory::Get(this);
	if (J)
	{
		J->LeaveHide();
		J->UnCrouch();
		J->SetActorLocation(Checkpoint + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
		if (AController* C = J->GetController()) C->SetControlRotation(FRotator(0, CheckpointYaw, 0));
		J->bInputLocked = false;
	}
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (It->bGuard) It->CalmDown();
	if (S)
	{
		if (bHavePhoto)
		{
			bHavePhoto = false;
			if (S->Photos.IsValidIndex(JobPhoto)) // they really take it: the print's gone
			{
				FNSPhoto& Ph = S->Photos[JobPhoto];
				Ph.Image = nullptr; Ph.bAlien = false; Ph.Caption = TEXT("Confiscated.");
			}
			JobPhoto = -1;
			SetStep(ENSMissionStep::GetIn);
			S->Toast(TEXT("They took the photo. \"No cameras past the lobby, custodian.\""), FLinearColor(1.f, .5f, .4f), 6.f);
		}
		else S->Toast(TEXT("Walked back to the closet. \"The restrooms are THAT way, custodian.\""), FLinearColor(1.f, .7f, .5f), 6.f);
	}
}

void ANSMission::OnFlash(const FVector& At, const ANSCharacter* By)
{
	const bool bOutOfSight = By && (By->IsHiddenFromGuards() || !IsTrespassing(By->GetActorLocation()));
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		ANSSupervisor* G = *It;
		if (!G->bGuard || G->IsGrabbed()) continue;
		const FVector Eye = G->GetActorLocation() + FVector(0, 0, G->HeadTop() * 0.85f);
		const float D = FVector::Dist(Eye, At);
		if (D > 1800.f) continue;
		FHitResult H;
		FCollisionQueryParams QP(TEXT("NSFlashLOS"), false, G);
		if (By) QP.AddIgnoredActor(By);
		if (GetWorld()->LineTraceSingleByChannel(H, Eye, At, ECC_Visibility, QP)) continue;
		if (bOutOfSight)
		{
			if (D < 900.f) G->Say(TEXT("...lightning?"), 2.f);
			continue;
		}
		// a flash at night is hard to miss, even from the corner of your eye
		G->Notice(At, 0.8f * FMath::Clamp(1.4f - D / 1800.f, 0.3f, 1.f));
	}
}

void ANSMission::OnBossPhoto()
{
	if (Step != ENSMissionStep::GetIn && Step != ENSMissionStep::Briefing) return;
	bHavePhoto = true;
	if (UNSStory* S = UNSStory::Get(this)) JobPhoto = S->Photos.Num() - 1;
	SetStep(ENSMissionStep::Escape);
}

void ANSMission::Tick(float Dt)
{
	Super::Tick(Dt);
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (Step != ENSMissionStep::Done) Elapsed += Dt;
	if (!bAimed && J && J->GetController())
	{
		bAimed = true;
		J->GetController()->SetControlRotation(FRotator(-24.f, CheckpointYaw, 0));
	}

	if (Step == ENSMissionStep::Briefing)
	{
		const UNSQuests* Q = UNSQuests::Get(this);
		const int32 C = Q ? Q->FindContact(Contact) : INDEX_NONE;
		if (Q && Q->Contacts.IsValidIndex(C) && Q->Contacts[C].bMet) SetStep(ENSMissionStep::GetIn);
	}
	if (Step == ENSMissionStep::Escape && J && FVector::Dist2D(J->GetActorLocation(), Checkpoint) < ExitRadius && FMath::Abs(J->GetActorLocation().Z - 92.f - Checkpoint.Z) < 200.f && CaughtT < 0.f)
	{
		SetStep(ENSMissionStep::Done);
	}
	// the end card's been up a while: on to the next night
	if (Step == ENSMissionStep::Done && !NextMap.IsEmpty() && !bLeft)
	{
		DoneT += Dt;
		if (DoneT > 14.f && FPackageName::DoesPackageExist(NextMap))
		{
			bLeft = true;
			if (UNSCarry* C = UNSCarry::Get(this)) C->Go(GetWorld(), NextMap);
			else UGameplayStatics::OpenLevel(this, FName(*NextMap));
		}
	}

	// caught: fade out, walked back, fade in
	float Black = 0.f;
	if (CaughtT >= 0.f)
	{
		const float Was = CaughtT;
		CaughtT += Dt;
		if (Was < 0.9f && CaughtT >= 0.9f) SendBack();
		Black = CaughtT < 0.9f ? FMath::Clamp((CaughtT - 0.35f) / 0.5f, 0.f, 1.f) : FMath::Clamp(1.f - (CaughtT - 1.3f) / 0.6f, 0.f, 1.f);
		if (CaughtT > 2.f) CaughtT = -1.f;
	}

	if (S)
	{
		float Detect = 0.f;
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (It->bGuard) Detect = FMath::Max(Detect, It->Suspicion);
		const bool bTucked = J && J->IsHiddenFromGuards();
		S->MissionObjective = Objective();
		S->Detect = CaughtT >= 0.f ? 1.f : Detect;
		S->bTrespass = J && IsTrespassing(J->GetActorLocation()) && !bTucked && Step != ENSMissionStep::Done;
		S->bHiddenNow = bTucked && Step != ENSMissionStep::Done;
		// (only while it's ours: a ladder or a tail starting over fades the screen too)
		if (CaughtT >= 0.f) { S->Blackout = Black; S->BlackoutText = TEXT("CAUGHT"); bOwnBlack = true; }
		else if (bOwnBlack) { S->Blackout = 0.f; bOwnBlack = false; }
		S->bCaughtNow = CaughtT >= 0.f;
	}
}
