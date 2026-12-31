#include "NSPlant.h"
#include "NSVoice.h"
#include "Components/AudioComponent.h"
#include "NSAssets.h"
#include "NSStory.h"
#include "NSInteract.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "NSRig.h"
#include "NSCharacter.h"
#include "EngineUtils.h"
#include "NSCarry.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimSequence.h"
#include "ProceduralMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "NSStealth.h"
#include "NSCarry.h"
#include "NSQuests.h"
#include "NightShift.h"
#include "Components/BoxComponent.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "NavMesh/RecastNavMesh.h"

static UStaticMeshComponent* MakePart(AActor* A, USceneComponent* Parent, const TCHAR* Name)
{
	UStaticMeshComponent* C = A->CreateDefaultSubobject<UStaticMeshComponent>(Name);
	C->SetupAttachment(Parent);
	return C;
}

static UInstancedStaticMeshComponent* MakeISM(AActor* A, USceneComponent* Parent, const TCHAR* Name, bool bCollide = false)
{
	UInstancedStaticMeshComponent* C = A->CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
	C->SetupAttachment(Parent);
	if (!bCollide) C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	return C;
}


// ============================================================================================ cow
static const FVector LegSock[4] = { FVector(55, -28, 65), FVector(55, 28, 65), FVector(-55, -28, 65), FVector(-55, 28, 65) };

ANSCow::ANSCow()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	BodyPivot = CreateDefaultSubobject<USceneComponent>(TEXT("BodyPivot"));
	BodyPivot->SetupAttachment(RootComponent);
	Body = MakePart(this, BodyPivot, TEXT("Body"));
	Head = MakePart(this, Body, TEXT("Head"));
	Tail = MakePart(this, Body, TEXT("Tail"));
	LegFL = MakePart(this, RootComponent, TEXT("LegFL"));
	LegFR = MakePart(this, RootComponent, TEXT("LegFR"));
	LegBL = MakePart(this, RootComponent, TEXT("LegBL"));
	LegBR = MakePart(this, RootComponent, TEXT("LegBR"));
	EarTag = MakePart(this, Head, TEXT("EarTag"));
	TagText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("TagText"));
	TagText->SetupAttachment(Head);
	for (UStaticMeshComponent* C : { Head.Get(), Tail.Get(), LegFL.Get(), LegFR.Get(), LegBL.Get(), LegBR.Get(), EarTag.Get() }) NoCollide(C);
	Body->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Body->SetCanEverAffectNavigation(false);    // she breathes and wanders: the navmesh would never stop rebuilding
}

void ANSCow::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Body->SetStaticMesh(NS::Mesh(TEXT("SM_CowBody")));
	Head->SetStaticMesh(NS::Mesh(TEXT("SM_CowHead")));
	Head->SetRelativeLocation(FVector(80, 0, 115));
	Tail->SetStaticMesh(NS::Mesh(TEXT("SM_CowTail")));
	Tail->SetRelativeLocation(FVector(-88, 0, 118));
	UStaticMeshComponent* Legs[4] = { LegFL, LegFR, LegBL, LegBR };
	for (int32 i = 0; i < 4; ++i)
	{
		Legs[i]->SetStaticMesh(NS::Mesh(TEXT("SM_CowLeg")));
		Legs[i]->SetRelativeLocation(LegSock[i]);
	}
	// a yellow ear tag hanging off her right ear, the number facing forward
	EarTag->SetStaticMesh(NS::Shape(TEXT("Cube")));
	EarTag->SetRelativeLocationAndRotation(FVector(38.f, 40.f, 9.f), FRotator(0, 0, -10.f));
	EarTag->SetRelativeScale3D(FVector(0.012f, 0.1f, 0.08f));
	EarTag->SetCastShadow(false);
	TagText->SetRelativeLocationAndRotation(FVector(38.9f, 40.f, 9.f), FRotator(0, 0, -10.f));
	TagText->SetHorizontalAlignment(EHTA_Center);
	TagText->SetVerticalAlignment(EVRTA_TextCenter);
	TagText->SetWorldSize(5.2f);
	TagText->SetTextRenderColor(FColor(40, 34, 30));
	TagText->SetCastShadow(false);
}

void ANSCow::BeginPlay()
{
	Super::BeginPlay();
	Phase = FMath::FRand() * 20.f;
	T = Phase;
	EatT = FMath::FRand() * 8.f;
	Home = GetActorLocation();
	WanderTarget = Home;
	PopT = bPopIn ? 0.f : 1.f;
	if (bLoose) State = ENSCowState::Loose;
	NextLook = T + FMath::FRandRange(1.f, 4.f);
	MooT = FMath::FRandRange(4.f, 60.f);
	OnConstruction(GetActorTransform());
	if (Tag <= 0) Tag = FMath::RandRange(100, 399);
	TagText->SetText(FText::AsNumber(Tag, &FNumberFormattingOptions::DefaultNoGrouping()));
	EarTag->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("FFD23F")), 0.55f));
	Tags.AddUnique(FName(*FString::Printf(TEXT("cow:%d"), Tag)));
	if (bWired)
	{
		// a transmitter strapped behind her horns: the lens sees it, nobody else does
		auto Lens = [this](const TCHAR* N, const TCHAR* Shape, FVector At, FVector Scale, FLinearColor Col, float Glow) {
			UStaticMeshComponent* C = NS::Part(this, Head, N, NS::Shape(Shape), At, FRotator::ZeroRotator, Scale);
			C->SetMaterial(0, NS::Flat(this, Col, 0.35f, Glow));
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->bVisibleInSceneCaptureOnly = true;
		};
		Lens(TEXT("WireBox"), TEXT("Cube"), FVector(24.f, 0, 45.f), FVector(0.22f, 0.18f, 0.11f), NS::Hex(TEXT("3A3A48")), 0.f);
		Lens(TEXT("WireLed"), TEXT("Sphere"), FVector(35.5f, -4.f, 46.f), FVector(0.035f), FLinearColor(0.1f, 1.f, 0.3f), 4.f);
		Lens(TEXT("WireLed2"), TEXT("Sphere"), FVector(35.5f, 4.f, 46.f), FVector(0.035f), FLinearColor(1.f, 0.7f, 0.1f), 4.f);
		Lens(TEXT("WireRod"), TEXT("Cylinder"), FVector(20.f, -5.f, 78.f), FVector(0.035f, 0.035f, 0.58f), NS::Hex(TEXT("2B2B35")), 0.f);
		Lens(TEXT("WireTip"), TEXT("Sphere"), FVector(20.f, -5.f, 109.f), FVector(0.12f), FLinearColor(1.f, 0.05f, 0.05f), 0.9f);
		Lens(TEXT("WireDish"), TEXT("Cylinder"), FVector(22.f, 8.f, 58.f), FVector(0.16f, 0.16f, 0.025f), NS::Hex(TEXT("C8CCD4")), 0.f);
	}
}

void ANSCow::PoseLegs(float Swing, float Flail)
{
	UStaticMeshComponent* Legs[4] = { LegFL, LegFR, LegBL, LegBR };
	for (int32 i = 0; i < 4; ++i)
	{
		const float Side = (i == 0 || i == 3) ? 1.f : -1.f;           // diagonal pairs move together (trot)
		const float Walk = FMath::Sin(WalkT) * 24.f * Swing * Side;
		const float Kick = FMath::Sin(T * 15.f + i * 1.7f) * 32.f * Flail;
		const float Splay = Flail * (i % 2 == 0 ? -14.f : 14.f);
		Legs[i]->SetRelativeRotation(FRotator(Walk + Kick, 0, Splay));
	}
}

void ANSCow::Grab()
{
	State = ENSCowState::Grabbed;
	NS::Play(this, TEXT("S_MooPanic"), GetActorLocation(), 0.9f, FMath::FRandRange(0.9f, 1.15f), 3500.f);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ANSCow::Drop(ANSGrinder* Into)
{
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	State = ENSCowState::Dropping;
	Grinder = Into;
	Vel = FVector(0, 0, 60.f);
}

void ANSCow::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	if (PopT < 1.f)
	{
		PopT = FMath::Min(1.f, PopT + Dt * 1.6f);
		SetActorScale3D(FVector(FMath::Max(0.01f, NS::Back(PopT))));
	}
	const float Breath = FMath::Sin(T * 2.1f);
	BodyPivot->SetRelativeScale3D(FVector(1.f, 1.f + Breath * 0.008f, 1.f + Breath * 0.014f));

	float HeadPitch = 0.f, HeadYaw = 0.f, HeadRoll = 0.f, TailYaw = FMath::Sin(T * 1.9f) * 22.f, BodyRoll = 0.f, BodyLift = 0.f;
	switch (State)
	{
	case ENSCowState::Penned:
	{
		MooT -= Dt;
		if (MooT <= 0.f)
		{
			MooT = FMath::FRandRange(25.f, 70.f);
			static const TCHAR* Moos[] = { TEXT("S_Moo0"), TEXT("S_Moo1"), TEXT("S_Moo2") };
			if (T > Phase + 3.f) NS::Play(this, Moos[FMath::RandRange(0, 2)], GetActorLocation() + FVector(80, 0, 110), 0.55f, FMath::FRandRange(0.85f, 1.2f), 2200.f);
		}
		// eat from the trough every so often, otherwise look around and chew
		const float Cyc = FMath::Fmod(T + EatT, 11.f);
		const float Eat = Cyc < 4.f ? NS::Smooth(FMath::Min(Cyc, 4.f - Cyc) * 1.5f) : 0.f;
		if (T > NextLook) { LookTarget = FMath::FRandRange(-28.f, 28.f); NextLook = T + FMath::FRandRange(2.f, 6.f); }
		LookYaw = FMath::FInterpTo(LookYaw, LookTarget, Dt, 2.5f);
		HeadPitch = -30.f * Eat + FMath::Sin(T * 7.f) * 2.f * Eat;
		HeadYaw = LookYaw * (1.f - Eat);
		HeadRoll = FMath::Sin(T * 5.f) * 3.f;
		PoseLegs(0.f, 0.f);
		break;
	}
	case ENSCowState::Grabbed:
		HeadYaw = FMath::Sin(T * 5.f) * 35.f;
		HeadPitch = 15.f + FMath::Sin(T * 9.f) * 10.f;
		TailYaw = FMath::Sin(T * 18.f) * 50.f;
		BodyRoll = FMath::Sin(T * 3.f) * 6.f;
		PoseLegs(0.f, 1.f);
		break;
	case ENSCowState::Dropping:
	{
		Vel.Z -= 1400.f * Dt;
		AddActorWorldOffset(Vel * Dt);
		AddActorWorldRotation(FRotator(0, 0, 90.f * Dt));
		PoseLegs(0.f, 1.f);
		HeadPitch = 30.f;
		if (Grinder.IsValid() && GetActorLocation().Z < Grinder->EatZ()) { Grinder->Eat(this); return; }
		if (GetActorLocation().Z < -500.f) { Destroy(); return; }
		break;
	}
	case ENSCowState::Loose:
	{
		MooT -= Dt;
		if (MooT <= 0.f)
		{
			MooT = FMath::FRandRange(9.f, 18.f);
			NS::Play(this, TEXT("S_Moo2"), GetActorLocation() + FVector(0, 0, 110), 0.8f, FMath::FRandRange(1.f, 1.25f), 2500.f);
		}
		FVector P = GetActorLocation();
		if (FollowTarget.IsValid())
		{
			// being led: trail along ~1.5 m behind whoever is leading
			const FVector L = FollowTarget->GetActorLocation();
			WanderTarget = L + ((P - L) * FVector(1, 1, 0)).GetSafeNormal() * 150.f;
			PauseT = FVector::Dist2D(P, L) < 200.f ? 0.25f : 0.f;
		}
		const FVector To = (WanderTarget - P) * FVector(1, 1, 0);
		if (PauseT > 0.f || To.Size() < 30.f)
		{
			if (PauseT <= 0.f) PauseT = FMath::FRandRange(2.f, 5.f);
			PauseT -= Dt;
			if (PauseT <= 0.f)
			{
				const FVector2D R = FMath::RandPointInCircle(WanderRadius);
				WanderTarget = Home + FVector(R.X, R.Y, 0);
			}
			WalkAmt = FMath::FInterpTo(WalkAmt, 0.f, Dt, 4.f);
			if (T > NextLook) { LookTarget = FMath::FRandRange(-35.f, 35.f); NextLook = T + FMath::FRandRange(1.f, 3.f); }
		}
		else
		{
			const float Want = To.Rotation().Yaw;
			const FRotator R = FMath::RInterpTo(GetActorRotation(), FRotator(0, Want, 0), Dt, FollowTarget.IsValid() ? 4.f : 2.f);
			SetActorRotation(R);
			WalkAmt = FMath::FInterpTo(WalkAmt, 1.f, Dt, 3.f);
			LookTarget = 0.f;
		}
		const float Speed = (FollowTarget.IsValid() ? 125.f : 75.f) * WalkAmt;
		SetActorLocation(P + GetActorForwardVector() * Speed * Dt, !FollowTarget.IsValid());   // a led cow doesn't snag
		WalkT += Dt * 7.f * WalkAmt;
		LookYaw = FMath::FInterpTo(LookYaw, LookTarget, Dt, 3.f);
		HeadYaw = LookYaw;
		HeadPitch = FMath::Sin(WalkT * 2.f) * 4.f * WalkAmt;
		BodyLift = FMath::Abs(FMath::Sin(WalkT)) * 3.f * WalkAmt;
		BodyRoll = FMath::Sin(WalkT) * 2.f * WalkAmt;
		PoseLegs(WalkAmt, 0.f);
		break;
	}
	}
	Head->SetRelativeRotation(FRotator(HeadPitch, HeadYaw, HeadRoll));
	Tail->SetRelativeRotation(FRotator(FMath::Sin(T * 1.3f) * 8.f, TailYaw, 0));
	BodyPivot->SetRelativeLocation(FVector(0, 0, BodyLift));
	BodyPivot->SetRelativeRotation(FRotator(0, 0, BodyRoll));
}

// ============================================================================================ pens
ANSCowPens::ANSCowPens()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Rails = MakeISM(this, RootComponent, TEXT("Rails"), true);
	Troughs = MakeISM(this, RootComponent, TEXT("Troughs"), true);
}

FVector ANSCowPens::StallLoc(int32 R, int32 C) const
{
	return FVector(C * StallWidth + StallWidth * 0.5f, -(R * RowPitch + 190.f), 0);
}

void ANSCowPens::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Rails->ClearInstances();
	Troughs->ClearInstances();
	Rails->SetStaticMesh(NS::Mesh(TEXT("SM_PenRail")));
	Troughs->SetStaticMesh(NS::Mesh(TEXT("SM_Trough")));
	const float SX = StallWidth / 240.f;
	for (int32 R = 0; R < Rows; ++R)
	{
		const float Y0 = -(R * RowPitch);
		for (int32 C = 0; C < Cols; ++C)
		{
			const float X = C * StallWidth + StallWidth * 0.5f;
			Troughs->AddInstance(FTransform(FRotator::ZeroRotator, FVector(X, Y0 - 40.f, 0), FVector(SX, 1, 1)));
			Rails->AddInstance(FTransform(FRotator::ZeroRotator, FVector(X, Y0 - 300.f, 0), FVector(SX, 1, 1)));       // back rail
		}
		for (int32 C = 0; C <= Cols; ++C)
		{
			// dividers between stalls, running front to back
			Rails->AddInstance(FTransform(FRotator(0, 90, 0), FVector(C * StallWidth, Y0 - 175.f, 0), FVector(1.f, 1, 0.85f)));
		}
	}
}

void ANSCowPens::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	for (int32 R = 0; R < Rows; ++R)
	{
		for (int32 C = 0; C < Cols; ++C)
		{
			FStall S;
			S.Loc = GetActorTransform().TransformPosition(StallLoc(R, C));
			const bool bKeep = KeepTag > 0 && R == FMath::Clamp(KeepRow, 0, Rows - 1) && C == FMath::Clamp(KeepCol, 0, Cols - 1);
			S.Cow = SpawnCow(S.Loc, false, bKeep ? KeepTag : 0, bKeep);
			Stalls.Add(S);
		}
	}
}

int32 ANSCowPens::NextTag()
{
	// three digits, never the kept cow's, no repeats while there are numbers left
	for (int32 Try = 0; Try < 500; ++Try)
	{
		const int32 N = TagRng.RandRange(100, 399);
		if (N == KeepTag || UsedTags.Contains(N)) continue;
		UsedTags.Add(N);
		return N;
	}
	return TagRng.RandRange(400, 999);
}

ANSCow* ANSCowPens::SpawnCow(const FVector& Loc, bool bPop, int32 Tag, bool bKeep)
{
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	const FRotator Face(0, GetActorRotation().Yaw + 90.f + FMath::FRandRange(-4.f, 4.f), 0);
	ANSCow* Cow = GetWorld()->SpawnActorDeferred<ANSCow>(ANSCow::StaticClass(), FTransform(Face, Loc), this, nullptr,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Cow)
	{
		Cow->bPopIn = bPop;
		Cow->Tag = Tag > 0 ? Tag : NextTag();
		Cow->bKeep = bKeep;
		Cow->bWired = bKeep && bKeepWired;
		UGameplayStatics::FinishSpawningActor(Cow, FTransform(Face, Loc));
	}
	return Cow;
}

void ANSCowPens::Tick(float Dt)
{
	Super::Tick(Dt);
	for (FStall& S : Stalls)
	{
		const bool bGone = !S.Cow.IsValid() || S.Cow->State != ENSCowState::Penned;
		if (!bGone || S.bReserved) continue;
		S.Empty += Dt;
		if (S.Empty > Refill)
		{
			S.Cow = SpawnCow(S.Loc, true);
			S.Empty = 0.f;
		}
	}
}

FVector ANSCowPens::ReserveStall(int32 Row, int32 Col)
{
	const int32 I = FMath::Clamp(Row, 0, Rows - 1) * Cols + FMath::Clamp(Col, 0, Cols - 1);
	if (!Stalls.IsValidIndex(I)) return GetActorLocation();
	FStall& S = Stalls[I];
	if (S.Cow.IsValid() && S.Cow->bKeep) return S.Loc;
	if (S.Cow.IsValid() && S.Cow->State == ENSCowState::Penned) S.Cow->Destroy();
	S.bReserved = true;
	return S.Loc;
}

ANSCow* ANSCowPens::PickCow()
{
	TArray<int32> Ok;
	for (int32 i = 0; i < Stalls.Num(); ++i)
	{
		if (Stalls[i].Cow.IsValid() && !Stalls[i].Cow->bKeep && Stalls[i].Cow->State == ENSCowState::Penned && Stalls[i].Cow->GetActorScale3D().X > 0.99f) Ok.Add(i);
	}
	if (Ok.Num() == 0) return nullptr;
	return Stalls[Ok[FMath::RandRange(0, Ok.Num() - 1)]].Cow.Get();
}

// ============================================================================================ claw
ANSClaw::ANSClaw()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RailA = MakePart(this, RootComponent, TEXT("RailA"));
	RailB = MakePart(this, RootComponent, TEXT("RailB"));
	Bridge = CreateDefaultSubobject<USceneComponent>(TEXT("Bridge"));
	Bridge->SetupAttachment(RootComponent);
	BridgeBeam = MakePart(this, Bridge, TEXT("BridgeBeam"));
	BridgeStripe = MakePart(this, Bridge, TEXT("BridgeStripe"));
	Trolley = MakePart(this, Bridge, TEXT("Trolley"));
	Cable = MakePart(this, Bridge, TEXT("Cable"));
	HubRoot = CreateDefaultSubobject<USceneComponent>(TEXT("HubRoot"));
	HubRoot->SetupAttachment(Bridge);
	Hub = MakePart(this, HubRoot, TEXT("Hub"));
	Prong0 = MakePart(this, HubRoot, TEXT("Prong0"));
	Prong1 = MakePart(this, HubRoot, TEXT("Prong1"));
	Prong2 = MakePart(this, HubRoot, TEXT("Prong2"));
	for (UStaticMeshComponent* C : { RailA.Get(), RailB.Get(), BridgeBeam.Get(), BridgeStripe.Get(), Trolley.Get(), Cable.Get(), Hub.Get(), Prong0.Get(), Prong1.Get(), Prong2.Get() }) NoCollide(C);
}

void ANSClaw::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	const FLinearColor Steel = NS::Hex(TEXT("3E6E75"));
	for (UStaticMeshComponent* R : { RailA.Get(), RailB.Get() })
	{
		R->SetStaticMesh(Cube);
		R->SetRelativeScale3D(FVector(RailLength / 100.f, 0.5f, 0.6f));
		R->SetMaterial(0, NS::Flat(this, Steel, 0.45f));
	}
	RailA->SetRelativeLocation(FVector(RailLength * 0.5f, 0, RailZ - 30.f));
	RailB->SetRelativeLocation(FVector(RailLength * 0.5f, Span, RailZ - 30.f));
	BridgeBeam->SetStaticMesh(Cube);
	BridgeBeam->SetRelativeLocation(FVector(0, Span * 0.5f, RailZ + 35.f));
	BridgeBeam->SetRelativeScale3D(FVector(0.8f, Span / 100.f + 0.6f, 0.7f));
	BridgeBeam->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("F7C531")), 0.4f));
	BridgeStripe->SetStaticMesh(Cube);
	BridgeStripe->SetRelativeLocation(FVector(0, Span * 0.5f, RailZ + 35.f));
	BridgeStripe->SetRelativeScale3D(FVector(0.82f, Span / 100.f + 0.62f, 0.16f));
	BridgeStripe->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("2B2B35")), 0.5f));
	Trolley->SetStaticMesh(NS::Mesh(TEXT("SM_ClawTrolley")));
	Cable->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
	Cable->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("2B2B35")), 0.4f));
	Hub->SetStaticMesh(NS::Mesh(TEXT("SM_ClawHub")));
	HubRoot->SetRelativeScale3D(FVector(ClawScale));
	UStaticMeshComponent* Pr[3] = { Prong0, Prong1, Prong2 };
	for (UStaticMeshComponent* P : Pr) P->SetStaticMesh(NS::Mesh(TEXT("SM_ClawProng")));
	Pos = FVector(RailLength * 0.5f, Span * 0.5f, TravelZ());
	From = To = Pos;
	Apply();
}

void ANSClaw::Apply()
{
	Bridge->SetRelativeLocation(FVector(Pos.X, 0, 0));
	Trolley->SetRelativeLocation(FVector(0, Pos.Y, RailZ + 70.f));
	const float Top = RailZ + 70.f;
	const float Len = FMath::Max(10.f, Top - Pos.Z);
	Cable->SetRelativeLocation(FVector(0, Pos.Y, Pos.Z + Len * 0.5f));
	Cable->SetRelativeScale3D(FVector(0.07f, 0.07f, Len / 100.f));
	HubRoot->SetRelativeLocation(FVector(0, Pos.Y, Pos.Z));
	UStaticMeshComponent* Pr[3] = { Prong0, Prong1, Prong2 };
	const float Pitch = FMath::Lerp(-38.f, 6.f, Grip);
	for (int32 i = 0; i < 3; ++i)
	{
		const float A = i * 120.f + 30.f;
		const FVector At(35.f * FMath::Cos(FMath::DegreesToRadians(A)), 35.f * FMath::Sin(FMath::DegreesToRadians(A)), -52.f);
		// each prong's +X faces the hub centre; pitch > 0 swings its tip in
		Pr[i]->SetRelativeLocation(At);
		Pr[i]->SetRelativeRotation(FRotator(0, A + 180.f, 0) + FRotator(0, 0, 0));
		Pr[i]->SetRelativeRotation(FQuat(FRotator(0, A + 180.f, 0)) * FQuat(FRotator(Pitch, 0, 0)));
	}
}

void ANSClaw::Go(ENSClawStep S, const FVector& Target)
{
	if (S == ENSClawStep::ToCow || S == ENSClawStep::ToGrinder || S == ENSClawStep::Raise)
	{
		NS::Play(this, TEXT("S_Whir"), GetActorTransform().TransformPosition(FVector(Pos.X, Pos.Y, RailZ)), 0.5f, S == ENSClawStep::Raise ? 1.3f : 1.f, 3500.f);
	}
	Step = S;
	StepT = 0.f;
	From = Pos;
	To = Target;
}

void ANSClaw::Tick(float Dt)
{
	Super::Tick(Dt);
	StepT += Dt;
	const FTransform& X = GetActorTransform();
	auto Travel = [&](float Speed) {
		const float Dur = FMath::Max(0.6f, FVector::Dist(From, To) / Speed);
		const float A = NS::Smooth(StepT / Dur);
		Pos = FMath::Lerp(From, To, A);
		return StepT >= Dur;
	};
	switch (Step)
	{
	case ENSClawStep::Wait:
		Grip = FMath::FInterpTo(Grip, 0.f, Dt, 4.f);
		if (ScriptTarget.IsValid() && StepT > 0.5f)
		{
			Held = ScriptTarget;
			ScriptTarget = nullptr;
			const FVector L = X.InverseTransformPosition(Held->GetActorLocation());
			Go(ENSClawStep::ToCow, FVector(L.X, L.Y, TravelZ()));
		}
		else if (StepT > WaitTime && Pens && !ScriptTarget.IsValid())
		{
			if (ANSCow* Cow = Pens->PickCow())
			{
				Held = Cow;
				const FVector L = X.InverseTransformPosition(Cow->GetActorLocation());
				Go(ENSClawStep::ToCow, FVector(L.X, L.Y, TravelZ()));
			}
		}
		break;
	case ENSClawStep::ToCow:
		if (ScriptTarget.IsValid() && Held != ScriptTarget)
		{
			// someone to fetch (the opening scene): let the cow it was going for be and go for them instead
			Held = ScriptTarget;
			ScriptTarget = nullptr;
			const FVector L = X.InverseTransformPosition(Held->GetActorLocation());
			Go(ENSClawStep::ToCow, FVector(L.X, L.Y, TravelZ()));
			break;
		}
		if (!Held.IsValid() || (Cast<ANSCow>(Held.Get()) && Cast<ANSCow>(Held.Get())->State != ENSCowState::Penned)) { Go(ENSClawStep::Wait, Pos); break; }
		if (!Cast<ANSCow>(Held.Get()))
		{
			// a moving target: keep re-aiming at it
			const FVector L = X.InverseTransformPosition(Held->GetActorLocation());
			To = FVector(L.X, L.Y, TravelZ());
		}
		if (Travel(420.f)) Go(ENSClawStep::Lower, FVector(Pos.X, Pos.Y, X.InverseTransformPosition(Held->GetActorLocation()).Z + 300.f));
		break;
	case ENSClawStep::Lower:
		if (ScriptTarget.IsValid() && Held != ScriptTarget)
		{
			Held = ScriptTarget;
			ScriptTarget = nullptr;
			const FVector L = X.InverseTransformPosition(Held->GetActorLocation());
			Go(ENSClawStep::ToCow, FVector(L.X, L.Y, TravelZ()));
			break;
		}
		if (Travel(260.f)) Go(ENSClawStep::Close, Pos);
		break;
	case ENSClawStep::Close:
		if (StepT == Dt) NS::Play(this, TEXT("S_Clank"), HubRoot->GetComponentLocation(), 0.7f, FMath::FRandRange(0.9f, 1.1f), 3000.f);
		Grip = FMath::Min(1.f, StepT / 0.5f);
		if (StepT > 0.6f)
		{
			if (Held.IsValid())
			{
				if (ANSCow* C = Cast<ANSCow>(Held.Get())) C->Grab();
				if (ANSSupervisor* P = Cast<ANSSupervisor>(Held.Get())) P->ClawGrab();
				Held->AttachToComponent(HubRoot, FAttachmentTransformRules::KeepWorldTransform);
			}
			Go(ENSClawStep::Raise, FVector(Pos.X, Pos.Y, TravelZ()));
		}
		break;
	case ENSClawStep::Raise:
		if (Travel(200.f))
		{
			FVector G = Grinder ? X.InverseTransformPosition(Grinder->Mouth()) : Pos;
			Go(ENSClawStep::ToGrinder, FVector(G.X, G.Y, TravelZ()));
		}
		break;
	case ENSClawStep::ToGrinder:
		if (Travel(380.f)) Go(ENSClawStep::LowerDrop, FVector(Pos.X, Pos.Y, TravelZ() - 40.f));
		break;
	case ENSClawStep::LowerDrop:
		if (Travel(150.f)) Go(ENSClawStep::Open, Pos);
		break;
	case ENSClawStep::Open:
		if (StepT == Dt) NS::Play(this, TEXT("S_Clank"), HubRoot->GetComponentLocation(), 0.6f, 1.2f, 3000.f);
		Grip = 1.f - FMath::Min(1.f, StepT / 0.35f);
		if (StepT > 0.15f && Held.IsValid())
		{
			if (ANSCow* C = Cast<ANSCow>(Held.Get())) C->Drop(Grinder);
			if (ANSSupervisor* P = Cast<ANSSupervisor>(Held.Get())) P->ClawDrop(Grinder);
			Held = nullptr;
		}
		if (StepT > 0.8f) Go(ENSClawStep::RaiseEmpty, FVector(Pos.X, Pos.Y, TravelZ()));
		break;
	case ENSClawStep::RaiseEmpty:
		if (Travel(200.f)) Go(ENSClawStep::Wait, Pos);
		break;
	}
	Apply();
}

// ============================================================================================ grinder
ANSGrinder::ANSGrinder()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	ShakeRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ShakeRoot"));
	ShakeRoot->SetupAttachment(RootComponent);
	Body = MakePart(this, ShakeRoot, TEXT("Body"));
	RollerA = MakePart(this, ShakeRoot, TEXT("RollerA"));
	RollerB = MakePart(this, ShakeRoot, TEXT("RollerB"));
	Lamp = MakePart(this, ShakeRoot, TEXT("Lamp"));
	Blobs = MakeISM(this, RootComponent, TEXT("Blobs"));
	Blobs->SetAbsolute(true, true, true);
	NoCollide(RollerA); NoCollide(RollerB); NoCollide(Lamp);
	// the body shakes while it grinds: a box that stays put keeps people clear of it on the navmesh instead
	// (it only blocks the Vehicle channel, which nothing uses: the navmesh counts it, the janitor and traces don't)
	Body->SetCanEverAffectNavigation(false);
	NavBlock = CreateDefaultSubobject<UBoxComponent>(TEXT("NavBlock"));
	NavBlock->SetupAttachment(RootComponent);
	NavBlock->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	NavBlock->SetCollisionResponseToAllChannels(ECR_Ignore);
	NavBlock->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Block);
	NavBlock->SetCanEverAffectNavigation(true);
	NavBlock->SetHiddenInGame(true);
}

void ANSGrinder::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Body->SetStaticMesh(NS::Mesh(TEXT("SM_GrinderBody")));
	if (const UStaticMesh* M = Body->GetStaticMesh())
	{
		const FBox B = M->GetBoundingBox();
		NavBlock->SetRelativeLocation(B.GetCenter());
		NavBlock->SetBoxExtent(B.GetExtent());
	}
	RollerA->SetStaticMesh(NS::Mesh(TEXT("SM_GrinderRoller")));
	RollerB->SetStaticMesh(NS::Mesh(TEXT("SM_GrinderRoller")));
	RollerA->SetRelativeLocation(FVector(-60, 0, 430));
	RollerB->SetRelativeLocation(FVector(60, 0, 430));
	Lamp->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Lamp->SetRelativeLocation(FVector(0, -265, 600));
	Lamp->SetRelativeScale3D(FVector(0.35f));
	Lamp->SetMaterial(0, NS::Flat(this, FLinearColor(1.f, .15f, .1f), 0.3f, 0.5f));
	Blobs->SetStaticMesh(NS::Mesh(TEXT("SM_MeatBlob")));
	Blobs->SetWorldTransform(FTransform::Identity);
}

// The cow goes in the top; what comes out of the chute on +Y drops into the meat pump (SM_MeatPump, a level prop) and
// is piped to the filling line's meat filler. A cow going in throws a little pink up out of the hopper that falls back.
static const FVector ChuteMouth(0, 312, 130);      // grinder-local: the chute's opening
static const float PumpInletZ = 104.f;             // the pump's funnel (top at z 112), under the mouth

void ANSGrinder::Emit(const FVector& P, const FVector& V, float Size, float KillZ)
{
	if (Live.Num() < 96) Live.Add({ P, V, 0.f, Size, KillZ });
}

void ANSGrinder::Eat(AActor* Victim)
{
	if (Victim) Victim->Destroy();
	Grind = 3.2f;
	NS::Play(this, TEXT("S_Grind"), Mouth(), 1.f, FMath::FRandRange(0.9f, 1.05f), 4500.f);
	// a comic burst of pink out of the hopper
	for (int32 i = 0; i < 7; ++i)
	{
		const FVector2D R = FMath::RandPointInCircle(1.f);
		Emit(Mouth() + FVector(R.X * 60.f, R.Y * 60.f, -80.f), FVector(R.X * 90.f, R.Y * 90.f, FMath::FRandRange(380.f, 520.f)),
			FMath::FRandRange(.7f, 1.1f), Mouth().Z - 110.f);
	}
}

void ANSGrinder::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	const float Busy = Grind > 0.f ? 1.f : 0.f;
	Grind = FMath::Max(0.f, Grind - Dt);
	SpinA += Dt * (70.f + 520.f * Busy);
	RollerA->SetRelativeRotation(FRotator(SpinA, 0, 0));
	RollerB->SetRelativeRotation(FRotator(-SpinA, 0, 0));
	const float Sh = Busy * 2.2f;
	ShakeRoot->SetRelativeLocation(FVector(FMath::Sin(T * 61.f) * Sh, FMath::Sin(T * 47.f) * Sh, FMath::Abs(FMath::Sin(T * 33.f)) * Sh));
	Lamp->SetVisibility(Busy > 0.f ? FMath::Fmod(T, 0.4f) < 0.2f : true);

	// ground meat out of the chute, down into the pump
	if (Busy > 0.f)
	{
		EmitAcc += Dt;
		while (EmitAcc > 0.09f)
		{
			EmitAcc -= 0.09f;
			const FVector P = GetActorTransform().TransformPosition(ChuteMouth + FVector(FMath::FRandRange(-8.f, 8.f), 0, FMath::FRandRange(-4.f, 4.f)));
			const FVector V = GetActorTransform().TransformVector(FVector(FMath::FRandRange(-12.f, 12.f), FMath::FRandRange(60.f, 110.f), FMath::FRandRange(-10.f, 15.f)));
			Emit(P, V, FMath::FRandRange(.35f, .55f), GetActorLocation().Z + PumpInletZ);
		}
	}
	Blobs->ClearInstances();
	for (int32 i = Live.Num() - 1; i >= 0; --i)
	{
		FBlob& B = Live[i];
		B.Life += Dt;
		B.V.Z -= 980.f * Dt;
		B.P += B.V * Dt;
		if ((B.V.Z < 0.f && B.P.Z < B.KillZ) || B.Life > 3.f || B.P.Z < GetActorLocation().Z) { Live.RemoveAtSwap(i); continue; }
		const float Sq = 1.f + FMath::Clamp(B.V.Size() / 2500.f, 0.f, .35f);
		Blobs->AddInstance(FTransform(B.V.Rotation(), B.P, FVector(Sq, 1.f / Sq, 1.f / Sq) * B.S), true);
	}
}

// ============================================================================================ mixer
ANSMixer::ANSMixer()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Tank = MakePart(this, RootComponent, TEXT("Tank"));
	Paddle = MakePart(this, RootComponent, TEXT("Paddle"));
	Goo = MakePart(this, RootComponent, TEXT("Goo"));
	Bubbles = MakeISM(this, RootComponent, TEXT("Bubbles"));
	NoCollide(Paddle); NoCollide(Goo);
}

void ANSMixer::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Tank->SetStaticMesh(NS::Mesh(TEXT("SM_MixerTank")));
	Paddle->SetStaticMesh(NS::Mesh(TEXT("SM_MixerPaddle")));
	Paddle->SetRelativeLocation(FVector(0, 0, 430.f));
	Goo->SetStaticMesh(NS::Mesh(TEXT("SM_GooSurface")));
	Goo->SetRelativeLocation(FVector(0, 0, GooZ));
	Bubbles->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Bubbles->SetMaterial(0, NS::Mat(TEXT("MI_VC_Gloss")));
	Bubbles->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("B6F25A")), 0.15f, 0.6f));
	Bubbles->SetAbsolute(false, false, false);
}

void ANSMixer::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	SplashAmt = FMath::FInterpTo(SplashAmt, 0.f, Dt, 1.5f);
	Paddle->SetRelativeRotation(FRotator(0, T * 60.f, 0));
	const float Wob = FMath::Sin(T * 2.3f) * 0.012f + FMath::Sin(T * 9.f) * 0.03f * SplashAmt;
	Goo->SetRelativeLocation(FVector(0, 0, GooZ + FMath::Sin(T * 1.7f) * 3.f + SplashAmt * 4.f * FMath::Sin(T * 12.f)));
	Goo->SetRelativeScale3D(FVector(1.f + Wob, 1.f - Wob, 1.f + SplashAmt * 0.6f));
	// bubbles rise out of the goo, swell, pop
	if (FMath::FRand() < Dt * (3.f + 10.f * SplashAmt))
	{
		const FVector2D R = FMath::RandPointInCircle(180.f);
		Bub.Add({ FVector(R.X, R.Y, GooZ), FMath::FRandRange(.12f, .3f), 0.f, FMath::FRandRange(.8f, 1.6f) });
		if (FMath::FRand() < 0.35f) NS::Play(this, TEXT("S_Bubble"), Surface(), 0.35f, FMath::FRandRange(0.7f, 1.4f), 1500.f);
	}
	Bubbles->ClearInstances();
	for (int32 i = Bub.Num() - 1; i >= 0; --i)
	{
		FBubble& B = Bub[i];
		B.Age += Dt;
		if (B.Age > B.Life) { Bub.RemoveAtSwap(i); continue; }
		const float A = B.Age / B.Life;
		const float S = B.S * NS::Back(FMath::Min(1.f, A * 3.f)) * (A > 0.9f ? (1.f - A) * 10.f : 1.f);
		Bubbles->AddInstance(FTransform(FRotator::ZeroRotator, B.P + FVector(0, 0, 4.f + A * 6.f), FVector(S, S, S * 0.8f)), false);
	}
}

// ============================================================================================ vat
ANSVat::ANSVat()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Stand = MakePart(this, RootComponent, TEXT("Stand"));
	Pivot = CreateDefaultSubobject<USceneComponent>(TEXT("Pivot"));
	Pivot->SetupAttachment(RootComponent);
	Vat = MakePart(this, Pivot, TEXT("Vat"));
	Stream = MakePart(this, RootComponent, TEXT("Stream"));
	Stream->SetAbsolute(false, true, true);
	NoCollide(Stream); NoCollide(Vat);
}

void ANSVat::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Stand->SetStaticMesh(NS::Mesh(TEXT("SM_VatStand")));
	Stand->SetRelativeScale3D(FVector(1.f, 1.f, 500.f / 300.f));
	Pivot->SetRelativeLocation(FVector(0, 0, 500.f));
	Vat->SetStaticMesh(NS::Mesh(TEXT("SM_Vat")));
	Stream->SetStaticMesh(NS::Mesh(TEXT("SM_GooStream")));
	Stream->SetVisibility(false);
}

void ANSVat::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	const float P = FMath::Fmod(T + PhaseOffset, Period) / Period;
	float Tilt = 0.f;
	if (P < 0.12f) Tilt = NS::Smooth(P / 0.12f);
	else if (P < 0.45f) Tilt = 1.f;
	else if (P < 0.57f) Tilt = 1.f - NS::Smooth((P - 0.45f) / 0.12f);
	const float Jiggle = (P > 0.12f && P < 0.45f) ? FMath::Sin(T * 13.f) * 0.6f : 0.f;
	Pivot->SetRelativeRotation(FRotator(-66.f * Tilt + Jiggle, 0, 0));
	const bool bPour = Tilt > 0.8f;
	if (bPour && !Stream->IsVisible()) NS::Play(this, TEXT("S_Pour"), Pivot->GetComponentLocation(), 0.7f, FMath::FRandRange(0.85f, 1.1f), 2500.f);
	Stream->SetVisibility(bPour);
	if (bPour)
	{
		const FVector Lip = Vat->GetComponentTransform().TransformPosition(FVector(118.f, 0, 112.f));
		const float Bottom = Mixer ? Mixer->Surface().Z : GetActorLocation().Z;
		const float Len = FMath::Max(10.f, Lip.Z - Bottom);
		const float W = 1.f + FMath::Sin(T * 17.f) * 0.08f;
		Stream->SetWorldLocationAndRotation(Lip, FRotator::ZeroRotator);
		Stream->SetWorldScale3D(FVector(W, 2.f - W, Len / 100.f));
		if (Mixer) Mixer->Splash(Dt * 0.4f);
	}
}

// ============================================================================================ filling line
// Line-local heights, matching the meshes (gen_meshes.py): SM_CanHopper's chute, the stations' tips, SM_CanOpen.
namespace CanLineDims
{
	static const float ChuteDeg = 35.47f, ChuteLen = 196.5f, ChuteEndZ = 91.f;
	static const float BeltZ = 90.f, CanFloor = 2.5f, Fill = 16.f, CanTop = 26.f, MeatScale = 0.42f;
	static const float ChemTip = 150.f, PowderTip = 152.f, MeatTip = 150.f, HeadUp = 170.f, HeadDown = 117.5f;
	static const float PortTop = 185.f, StripLen = 79.f, StripW = 21.5f;     // the wall port (build_plant.py HOLE_Z1)
	static const int32 MaxGrains = 160;
}

ANSCanLine::ANSCanLine()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Belt = MakeISM(this, RootComponent, TEXT("Belt"), true);
	Cans = MakeISM(this, RootComponent, TEXT("Cans"));
	Liquid = MakeISM(this, RootComponent, TEXT("Liquid"));
	Powder = MakeISM(this, RootComponent, TEXT("Powder"));
	Meat = MakeISM(this, RootComponent, TEXT("Meat"));
	Lids = MakeISM(this, RootComponent, TEXT("Lids"));
	Grains = MakeISM(this, RootComponent, TEXT("Grains"));
	Strips = MakeISM(this, RootComponent, TEXT("Strips"));
	Stream = MakePart(this, RootComponent, TEXT("Stream"));
	Dust = MakePart(this, RootComponent, TEXT("Dust"));
	Head = MakePart(this, RootComponent, TEXT("Head"));
	NoCollide(Stream); NoCollide(Dust); NoCollide(Head);
	for (UInstancedStaticMeshComponent* C : { Liquid.Get(), Powder.Get(), Grains.Get(), Strips.Get() }) C->SetCastShadow(false);
	Stream->SetCastShadow(false); Dust->SetCastShadow(false);
}

void ANSCanLine::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	using namespace CanLineDims;
	Belt->SetStaticMesh(NS::Mesh(TEXT("SM_ConveyorSeg")));
	Cans->SetStaticMesh(NS::Mesh(TEXT("SM_CanOpen")));
	Meat->SetStaticMesh(NS::Mesh(TEXT("SM_MeatBlob")));
	Lids->SetStaticMesh(NS::Mesh(TEXT("SM_CanLid")));
	Head->SetStaticMesh(NS::Mesh(TEXT("SM_SeamerHead")));
	Liquid->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
	Stream->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
	Dust->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
	Powder->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Grains->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Strips->SetStaticMesh(NS::Shape(TEXT("Cube")));
	UMaterialInterface* Lime = NS::Flat(this, NS::Hex(TEXT("8BEA3C")), 0.2f, 0.55f);
	UMaterialInterface* Cream = NS::Flat(this, NS::Hex(TEXT("F3ECDC")), 0.9f);
	Liquid->SetMaterial(0, Lime);
	Stream->SetMaterial(0, Lime);
	Powder->SetMaterial(0, Cream);
	Dust->SetMaterial(0, Cream);
	Grains->SetMaterial(0, Cream);
	Strips->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("8FB7C6")), 0.35f));
	Stream->SetVisibility(false);
	Dust->SetVisibility(false);
	Belt->ClearInstances();
	for (int32 i = 0; i < Segments; ++i) Belt->AddInstance(FTransform(FVector(i * 200.f + 100.f, 0, 0)));
	Head->SetRelativeLocation(FVector(LidX, 0, HeadUp));
}

FVector ANSCanLine::Pose(float S, float& OutPitch) const
{
	using namespace CanLineDims;
	const float Ca = FMath::Cos(FMath::DegreesToRadians(ChuteDeg)), Sa = FMath::Sin(FMath::DegreesToRadians(ChuteDeg));
	const float Cx = S < 0.f ? S * Ca : S, Cz = S < 0.f ? ChuteEndZ - S * Sa : ChuteEndZ;
	const float A = NS::Smooth((S + 12.f) / 24.f);
	OutPitch = FMath::Lerp(-ChuteDeg, 0.f, A);
	return FVector(FMath::Lerp(Cx, S, A), 0, FMath::Lerp(Cz, BeltZ, A));
}

void ANSCanLine::Tick(float Dt)
{
	Super::Tick(Dt);
	using namespace CanLineDims;
	T += Dt;
	const float P = Pitch, Cyc = MoveTime + DwellTime;
	const int32 N = FMath::FloorToInt(T / Cyc);
	const float F = T - N * Cyc;
	const bool bDwell = F >= MoveTime;
	const float Mv = bDwell ? 1.f : NS::Smooth(F / MoveTime), U = bDwell ? (F - MoveTime) / DwellTime : 0.f;
	// the stops: Base + k * Pitch, counting from the chemical filler; the stations snap to them
	const float Base = FMath::Fmod(FMath::Fmod(ChemX, P) + P, P);
	auto Snap = [&](float X) { return Base + FMath::RoundToFloat((X - Base) / P) * P; };
	const float Chem = Snap(ChemX), Pow = Snap(PowderX), MeatAt = Snap(MeatX), Lid = Snap(LidX);
	// how far each station has got with the can at its stop (the ones already past it are done)
	const float ChemA = bDwell ? FMath::Clamp((U - 0.08f) / 0.6f, 0.f, 1.f) : 0.f;
	const float PowA = bDwell ? FMath::Clamp((U - 0.25f) / 0.45f, 0.f, 1.f) : 0.f;
	const float Drop = bDwell ? FMath::Clamp(U / 0.22f, 0.f, 1.f) : 0.f;
	const float Press = !bDwell ? 0.f : U < 0.1f ? 0.f : U < 0.32f ? NS::Smooth((U - 0.1f) / 0.22f) : U < 0.5f ? 1.f : 1.f - NS::Smooth((U - 0.5f) / 0.3f);
	const float LidA = (bDwell && U >= 0.32f) ? 1.f : 0.f;
	auto Done = [&](float D, float X, float A) { return D - P >= X - 1.f ? 1.f : FMath::Abs(D - X) < 1.f ? A : 0.f; };
	const float FloorZ = BeltZ + CanFloor;
	const FTransform& W = GetActorTransform();

	Cans->ClearInstances(); Liquid->ClearInstances(); Powder->ClearInstances(); Meat->ClearInstances(); Lids->ClearInstances();
	TArray<float, TInlineAllocator<4>> Pushes;
	const int32 JMin = FMath::FloorToInt((-ChuteLen - P - Base) / P), JMax = FMath::CeilToInt((ExitX + 110.f + P - Base) / P);
	for (int32 J = JMin; J <= JMax; ++J)
	{
		const float D = Base + J * P, S = D - P * (1.f - Mv);
		if (S < -ChuteLen - P || S > ExitX + 110.f) continue;
		const int32 Id = J - N;
		const float Yaw = float((Id * 47) % 360);
		float Pt = 0.f;
		const FVector L = Pose(S, Pt);
		Cans->AddInstance(FTransform(FRotator(Pt, Yaw, 0), L), false);
		if (FMath::Abs(S - (ExitX - 8.f)) < 40.f) Pushes.Add(S - (ExitX - 8.f));
		const float C = Done(D, Chem, ChemA);
		if (C <= 0.f) continue;
		const float H = FMath::Max(0.3f, Fill * C);
		Liquid->AddInstance(FTransform(FRotator::ZeroRotator, FVector(L.X, 0, FloorZ + H / 2.f), FVector(0.19f, 0.19f, H / 100.f)), false);
		const float Pw = Done(D, Pow, PowA);
		if (Pw > 0.f)
		{
			const float R = 0.13f * FMath::Sqrt(Pw);
			Powder->AddInstance(FTransform(FRotator::ZeroRotator, FVector(L.X, 0, FloorZ + Fill + 0.4f), FVector(R, R, 0.05f * Pw)), false);
		}
		// the meat: hangs off the nozzle while its can comes in, drops at the stop, then rides in the can
		if (FMath::Abs(D - MeatAt) < 1.f)
		{
			const float Rest = FloorZ + Fill + 3.f, Tip = MeatTip - 4.f, G = bDwell ? 1.f : Mv;
			const float Mz = bDwell ? FMath::Lerp(Tip, Rest, Drop * Drop) : Tip + 2.f * (1.f - G);
			Meat->AddInstance(FTransform(FRotator(0, Id * 61.f, 0), FVector(bDwell ? L.X : MeatAt, 0, Mz), FVector(MeatScale * (0.3f + 0.7f * G))), false);
		}
		else if (D - P >= MeatAt - 1.f)
		{
			Meat->AddInstance(FTransform(FRotator(0, Id * 61.f, 0), FVector(L.X, 0, FloorZ + Fill + 3.f), FVector(MeatScale)), false);
		}
		if (Done(D, Lid, LidA) > 0.f) Lids->AddInstance(FTransform(FRotator(0, Yaw, 0), FVector(L.X, 0, L.Z + CanTop)), false);
	}

	// the chemical squirt
	const bool bSquirt = bDwell && U > 0.08f && U < 0.7f;
	Stream->SetVisibility(bSquirt);
	if (bSquirt)
	{
		const float Bottom = FloorZ + Fill * ChemA, Len = ChemTip - Bottom, Wd = 1.f + FMath::Sin(T * 31.f) * 0.12f;
		Stream->SetRelativeLocationAndRotation(FVector(Chem, 0, Bottom + Len / 2.f), FRotator::ZeroRotator);
		Stream->SetRelativeScale3D(FVector(0.045f * Wd, 0.045f * Wd, Len / 100.f));
		if (LastSquirt != N) { LastSquirt = N; NS::Play(this, TEXT("S_Pour"), W.TransformPosition(FVector(Chem, 0, 130)), 0.12f, FMath::FRandRange(1.6f, 1.9f), 1100.f); }
	}
	// flavour dust: a thin pour with a few specks drifting off it
	const bool bPour = bDwell && U > 0.08f && U < 0.45f;
	Dust->SetVisibility(bPour);
	if (bPour)
	{
		const float Bottom = FloorZ + Fill, Len = PowderTip - Bottom, Wd = 1.f + FMath::Sin(T * 23.f) * 0.2f;
		Dust->SetRelativeLocationAndRotation(FVector(Pow, 0, Bottom + Len / 2.f), FRotator::ZeroRotator);
		Dust->SetRelativeScale3D(FVector(0.022f * Wd, 0.022f * Wd, Len / 100.f));
		GrainAcc += Dt * 90.f;
		for (; GrainAcc >= 1.f; GrainAcc -= 1.f)
			if (GrainList.Num() < MaxGrains)
				GrainList.Add({ FVector(Pow + FMath::FRandRange(-3.f, 3.f), FMath::FRandRange(-3.f, 3.f), PowderTip - FMath::FRandRange(2.f, 20.f)),
					-FMath::FRandRange(5.f, 40.f), FMath::FRandRange(0.004f, 0.008f) });
	}
	Grains->ClearInstances();
	for (int32 i = GrainList.Num() - 1; i >= 0; --i)
	{
		FGrain& G = GrainList[i];
		G.Vz -= 980.f * Dt;
		G.P.Z += G.Vz * Dt;
		if (G.P.Z < FloorZ + Fill + 1.f) { GrainList.RemoveAtSwap(i); continue; }
		Grains->AddInstance(FTransform(FRotator::ZeroRotator, G.P, FVector(G.S)), false);
	}
	// the lid press
	Head->SetRelativeLocation(FVector(Lid, 0, HeadUp - (HeadUp - HeadDown) * Press));
	if (LidA > 0.f && LastPress != N) { LastPress = N; NS::Play(this, TEXT("S_Clank"), W.TransformPosition(FVector(Lid, 0, 140)), 0.22f, FMath::FRandRange(1.25f, 1.45f), 1400.f); }
	// the strip curtain: the strips a can passes under swing out of its way
	Strips->ClearInstances();
	const float Hx = ExitX - 8.f;
	for (int32 i = 0; i < 6; ++i)
	{
		const float Y = (i - 2.5f) * StripW, Ay = FMath::Abs(Y), Wt = Ay < 20.f ? 1.f : Ay < 40.f ? 0.35f : 0.08f;
		float Push = 0.f;
		for (float Dd : Pushes) if (Dd > -14.f && Dd < 26.f) Push = FMath::Max(Push, FMath::Sin(PI * (Dd + 14.f) / 40.f));
		const float Th = 50.f * Push * Wt + 1.5f * FMath::Sin(T * 1.7f + i * 1.3f);
		const float R = FMath::DegreesToRadians(Th);
		Strips->AddInstance(FTransform(FRotator(Th, 0, 0), FVector(Hx + FMath::Sin(R) * StripLen / 2.f, Y, PortTop - FMath::Cos(R) * StripLen / 2.f),
			FVector(0.008f, (StripW - 1.f) / 100.f, StripLen / 100.f)), false);
	}
}

// ============================================================================================ poop
ANSPoop::ANSPoop()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Splat = MakePart(this, RootComponent, TEXT("Splat"));
	Pile = MakePart(this, RootComponent, TEXT("Pile"));
	Flies = MakeISM(this, RootComponent, TEXT("Flies"));
	Suds = MakeISM(this, RootComponent, TEXT("Suds"));
	NoCollide(Splat); NoCollide(Pile);
}

void ANSPoop::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	// each kind is a heap (it shrinks as you scrub) over a flat splat (it fades out)
	const TCHAR* Meshes[][2] = {
		{ TEXT("SM_Poop"), TEXT("SM_PoopSplat") }, { TEXT("SM_GooPuddle"), TEXT("SM_GooSplat") },
		{ TEXT("SM_Stuffing"), TEXT("SM_StuffingScatter") }, { TEXT("SM_ScorchBits"), TEXT("SM_Scorch") },
		{ nullptr, TEXT("SM_WaterPuddle") }, { TEXT("SM_CoffeeCup"), TEXT("SM_CoffeeSpill") } };
	const int32 K = FMath::Clamp((int32)Kind, 0, 5);
	Pile->SetStaticMesh(Meshes[K][0] ? NS::Mesh(Meshes[K][0]) : nullptr);
	Splat->SetStaticMesh(NS::Mesh(Meshes[K][1]));
	Splat->SetRelativeLocation(FVector(0, 0, 0.3f));
	Pile->SetRelativeLocation(FVector(0, 0, 1.f));
	Flies->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Flies->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("1E1E26")), 0.3f));
	Suds->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Suds->SetMaterial(0, NS::Flat(this, FLinearColor(.9f, .97f, 1.f), 0.1f, 0.7f));
	SetActorScale3D(FVector(Size));
}

void ANSPoop::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	T = FMath::FRand() * 10.f;
}

void ANSPoop::Scrub(float Dt)
{
	if (Dirt <= 0.f) return;
	Dirt = FMath::Max(0.f, Dirt - Dt / 2.4f);
	ScrubSfx -= Dt;
	if (ScrubSfx <= 0.f) { ScrubSfx = 0.42f; NS::Play(this, Kind == ENSMessKind::Goo || Kind == ENSMessKind::Water ? TEXT("S_Squelch") : TEXT("S_Scrub"), GetActorLocation(), 0.7f, FMath::FRandRange(0.9f, 1.15f), 1200.f); }
	Wobble = 1.f;
	SudsAmt = FMath::Min(1.f, SudsAmt + Dt * 4.f);
	if (Dirt <= 0.f)
	{
		Sparkle = 0.f;
		NS::Play2D(this, TEXT("S_Sparkle"), 0.8f);
		if (UNSCarry* C = UNSCarry::Get(this)) C->MarkGone(this);
		if (UNSStory* S = UNSStory::Get(this))
		{
			S->OnMessCleaned(Job);
			S->Toast(TEXT("Sparkling!"), FLinearColor(.7f, .95f, 1.f), 2.f);
		}
		if (bHasPrize)
		{
			FActorSpawnParameters P;
			P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			ANSPickup* Prize = GetWorld()->SpawnActorDeferred<ANSPickup>(ANSPickup::StaticClass(),
				FTransform(FRotator(0, 30, 0), GetActorLocation() + FVector(0, 0, 25.f)), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (Prize)
			{
				Prize->Item = TEXT("BustedPolaroid");
				Prize->MeshName = TEXT("SM_PolaroidBusted");
				Prize->MeshScale = FVector(1.6f);
				Prize->bBob = true;
				UGameplayStatics::FinishSpawningActor(Prize, FTransform(FRotator(0, 30, 0), GetActorLocation() + FVector(0, 0, 25.f)));
			}
		}
	}
}

void ANSPoop::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	Wobble = FMath::FInterpTo(Wobble, 0.f, Dt, 5.f);
	SudsAmt = FMath::FInterpTo(SudsAmt, 0.f, Dt, 0.7f);
	const float D = FMath::Max(Dirt, 0.f);
	const float Sq = FMath::Sin(T * 22.f) * 0.12f * Wobble;
	Pile->SetRelativeScale3D(FVector((0.2f + 0.8f * D) * (1.f + Sq), (0.2f + 0.8f * D) * (1.f + Sq), (0.2f + 0.8f * D) * (1.f - Sq)));
	Pile->SetVisibility(D > 0.f);
	Splat->SetRelativeScale3D(FVector(0.3f + 0.7f * D, 0.3f + 0.7f * D, 1.f));
	Splat->SetVisibility(D > 0.f);

	Flies->ClearInstances();
	if (D > 0.f && Kind == ENSMessKind::Poop)
	{
		for (int32 i = 0; i < 3; ++i)
		{
			const float A = T * (2.2f + i * 0.7f) + i * 2.1f;
			const FVector P(FMath::Cos(A) * (28.f + i * 6.f), FMath::Sin(A * 1.3f) * (24.f + i * 5.f), 42.f + 9.f * FMath::Sin(A * 2.7f + i));
			Flies->AddInstance(FTransform(FRotator::ZeroRotator, P, FVector(0.028f)), false);
		}
	}
	Suds->ClearInstances();
	const float Burst = Sparkle >= 0.f ? Sparkle : -1.f;
	if (Sparkle >= 0.f) Sparkle += Dt;
	for (int32 i = 0; i < 9; ++i)
	{
		const float A = i * 0.698f + T * 0.4f;
		if (Burst >= 0.f && Burst < 1.f)
		{
			const float R = 20.f + 70.f * Burst;
			const float S = 0.12f * (1.f - Burst);
			Suds->AddInstance(FTransform(FRotator::ZeroRotator, FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 10.f + 50.f * Burst + 10.f * FMath::Sin((float)i)), FVector(S)), false);
		}
		else if (SudsAmt > 0.02f && D > 0.f)
		{
			const float R = 18.f + 10.f * FMath::Sin(i * 3.1f);
			const float S = (0.05f + 0.04f * FMath::Sin(T * 5.f + i)) * SudsAmt;
			Suds->AddInstance(FTransform(FRotator::ZeroRotator, FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 4.f + 6.f * FMath::Abs(FMath::Sin((float)i + T * 2.f))), FVector(S)), false);
		}
	}
}

// ============================================================================================ people
ANSSupervisor::ANSSupervisor()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Capsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Capsule"));
	Capsule->SetupAttachment(RootComponent);
	Capsule->InitCapsuleSize(32.f, 92.f);
	Capsule->SetRelativeLocation(FVector(0, 0, 94.f));
	Capsule->SetCollisionProfileName(TEXT("BlockAllDynamic"));     // the janitor bumps into people
	Capsule->SetCanEverAffectNavigation(false);                    // they walk about: they're not part of the navmesh
	// ...but never stands on them (someone walking into you would lift you onto their shoulders)
	Capsule->SetWalkableSlopeOverride(FWalkableSlopeOverride(EWalkableSlopeBehavior::WalkableSlope_Unwalkable, 0.f));
	Capsule->CanCharacterStepUpOn = ECB_No;
	Driver = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Driver"));
	Driver->SetupAttachment(RootComponent);
	Driver->SetRelativeRotation(FRotator(0, -90.f, 0));          // the mannequin faces +Y
	Driver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Driver->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Driver->SetCastShadow(false);
	Disguise = CreateDefaultSubobject<UNSSkin>(TEXT("Disguise"));
	Disguise->SetupAttachment(Driver);
	TrueForm = CreateDefaultSubobject<UNSSkin>(TEXT("TrueForm"));
	TrueForm->SetupAttachment(Driver);
	Bark = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Bark"));
	Bark->SetupAttachment(RootComponent);
	TorchBeam = CreateDefaultSubobject<USpotLightComponent>(TEXT("TorchBeam"));
	TorchBeam->SetupAttachment(RootComponent);
	TorchBeam->SetIntensityUnits(ELightUnits::Candelas);
	TorchBeam->SetIntensity(110.f);
	TorchBeam->SetAttenuationRadius(1500.f);
	TorchBeam->SetOuterConeAngle(24.f);
	TorchBeam->SetInnerConeAngle(13.f);
	TorchBeam->SetLightColor(FLinearColor(1.f, .93f, .78f));
	TorchBeam->SetCastShadows(true);
	TorchBeam->SetVolumetricScatteringIntensity(1.5f);
	TorchBeam->SetVisibility(false);
}

void ANSSupervisor::BeginPlay()
{
	Super::BeginPlay();
	if (USkeletalMesh* M = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple")))
	{
		Driver->SetSkeletalMeshAsset(M);
	}
	Driver->SetAnimInstanceClass(UNSLocoAnim::StaticClass());
	Anim = Cast<UNSLocoAnim>(Driver->GetAnimInstance());
	if (Anim)
	{
		Anim->Idle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle"));
		Anim->Walk = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd.MF_Unarmed_Walk_Fwd"));
		Anim->Jog = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd.MF_Unarmed_Jog_Fwd"));
		Anim->IdleOffset = FMath::FRand() * 7.f;
		Anim->IdleRate = FMath::FRandRange(0.9f, 1.1f);
	}
	Driver->SetVisibility(false);          // it only drives the bones
	Disguise->Load(Body, Driver);
	Disguise->SetVisibility(true);
	Scale = BodyScale * Disguise->ScaleHint;             // the blueprint says how tall this body stands
	Driver->SetRelativeScale3D(FVector(Scale));
	if (Anim)
	{
		Anim->ShapeDef = Disguise->Shape;                // cartoon proportions the body was modelled for
		Anim->ArmSpread = Disguise->ArmSpread;
		Anim->LegSpread = Disguise->LegSpread;
	}
	if (bHuman || Alien.IsEmpty())
	{
		TrueForm->SetVisibility(false);    // what you see is what the lens sees
	}
	else
	{
		TrueForm->Load(Alien, Driver);
		TrueForm->SetVisibility(true);
		TrueForm->bOnDemand = true;                      // only skinned when a photo is taken
		Disguise->bHiddenInSceneCapture = true;          // the lens doesn't see the costume...
		TrueForm->bVisibleInSceneCaptureOnly = true;     // ...it sees this
		Disguise->SyncRigid();
		TrueForm->SyncRigid();
	}
	BuildEyes();
	Bark->SetRelativeLocation(FVector(0, 0, HeadTop() + 22.f));
	Bark->SetHorizontalAlignment(EHTA_Center);
	Bark->SetWorldSize(9.f);
	Bark->SetTextRenderColor(FColor(255, 255, 255));
	Bark->SetText(FText::GetEmpty());
	if (Waypoints.Num() == 0) Waypoints.Add(GetActorLocation());
	if (bGuard && bTorch)
	{
		// held at the hip, pointing where they look
		TorchBeam->SetRelativeLocation(FVector(22.f, 18.f, HeadTop() * 0.58f));
		TorchBeam->SetVisibility(true);
	}
	T = FMath::FRand() * 10.f;
	Pause = FMath::FRandRange(0.5f, 2.f);
}

void ANSSupervisor::BuildEyes()
{
	const FTransform HeadBind = Disguise->BindCS(TEXT("head"));
	const FVector UpLocal = HeadBind.InverseTransformVectorNoScale(FVector::UpVector).GetSafeNormal();
	UMaterialInterface* WhiteMat = NS::Flat(this, FLinearColor(0.97f, 0.97f, 0.95f), 0.2f, 0.28f);
	UMaterialInterface* PupilMat = NS::Flat(this, FLinearColor(0.012f, 0.012f, 0.016f), 0.12f);
	UStaticMesh* Ball = NS::Shape(TEXT("Sphere"));
	int32 i = 0;
	for (const UNSSkin::FEye& E : Disguise->Eyes)
	{
		USceneComponent* Pivot = NewObject<USceneComponent>(this, *FString::Printf(TEXT("EyePivot%d"), i));
		Pivot->SetupAttachment(Driver, TEXT("head"));
		Pivot->RegisterComponent();
		// eyes were placed in the stylized bind pose; express them in the head bone's space
		const FVector Loc = HeadBind.InverseTransformPosition(E.Pos);
		const FVector Fwd = HeadBind.InverseTransformVectorNoScale(E.Dir).GetSafeNormal();
		const FQuat Rest = FRotationMatrix::MakeFromXZ(Fwd, UpLocal).ToQuat();
		Pivot->SetRelativeLocationAndRotation(Loc, Rest);
		auto Part = [&](const TCHAR* N, const FVector& L, const FVector& S, UMaterialInterface* M) {
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("%s%d"), N, i));
			C->SetupAttachment(Pivot);
			C->RegisterComponent();
			C->SetStaticMesh(Ball);
			C->SetMaterial(0, M);
			C->SetRelativeLocation(L);
			C->SetRelativeScale3D(S);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			if (!bHuman && !Alien.IsEmpty()) C->bHiddenInSceneCapture = true;   // part of the costume
			EyeParts.Add(C);
		};
		Part(TEXT("EyeWhite"), FVector::ZeroVector, FVector(E.Radius * 2.f / 100.f), WhiteMat);
		const float P = E.Pupil * 2.f / 100.f;
		Part(TEXT("Pupil"), FVector(E.Radius * 0.9f, 0, 0), FVector(P * 0.5f, P, P), PupilMat);
		EyePivots.Add(Pivot);
		EyeRest.Add(Rest);
		EyeNow.Add(Rest);
		EyeWonk.Add(FMath::FRandRange(-5.f, 5.f));      // googly: they never quite agree
		// the eyelid: a half shell just proud of the eyeball, hinged on the eye's side-to-side axis. Swung right back
		// it hides behind the brow; swung forward it shuts the eye. It does not follow the gaze.
		UProceduralMeshComponent* Lid = nullptr;
		if (E.Lid >= 0.f)
		{
			USceneComponent* Hinge = NewObject<USceneComponent>(this, *FString::Printf(TEXT("LidHinge%d"), i));
			Hinge->SetupAttachment(Driver, TEXT("head"));
			Hinge->RegisterComponent();
			Hinge->SetRelativeLocationAndRotation(Loc, Rest);
			Lid = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("Lid%d"), i));
			Lid->SetupAttachment(Hinge);
			Lid->RegisterComponent();
			Lid->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Lid->SetCastShadow(false);
			if (!bHuman && !Alien.IsEmpty()) Lid->bHiddenInSceneCapture = true;
			const float R = E.Radius * 1.075f, Rin = E.Radius * 0.99f;
			const int32 Rings = 9, Segs = 24;
			TArray<FVector> V, N;
			TArray<int32> Tri;
			TArray<FVector2D> UV;
			TArray<FLinearColor> Col;
			auto Quad = [&](int32 a, int32 b, int32 c, int32 d, const FVector& Out)
			{
				// front faces wind so that (b - a) x (c - a) points inward (see the people meshes)
				auto Add3 = [&](int32 p, int32 q, int32 r)
				{
					if (FVector::DotProduct(FVector::CrossProduct(V[q] - V[p], V[r] - V[p]), Out) > 0.f) Swap(q, r);
					Tri.Add(p); Tri.Add(q); Tri.Add(r);
				};
				Add3(a, b, c); Add3(a, c, d);
			};
			// dome: x >= 0 (the shut position covers the front of the eye)
			for (int32 r = 0; r <= Rings; ++r)
				for (int32 s = 0; s <= Segs; ++s)
				{
					const float Th = (PI * 0.5f) * r / Rings, Ph = 2.f * PI * s / Segs;      // Th: from the pole (+X) to the rim
					const FVector Dn(FMath::Cos(Th), FMath::Sin(Th) * FMath::Cos(Ph), FMath::Sin(Th) * FMath::Sin(Ph));
					V.Add(Dn * R); N.Add(Dn); UV.Add(FVector2D(0, 0)); Col.Add(FLinearColor::White);
				}
			for (int32 r = 0; r < Rings; ++r)
				for (int32 s = 0; s < Segs; ++s)
				{
					const int32 a = r * (Segs + 1) + s, b = a + 1, c = a + Segs + 2, d = a + Segs + 1;
					Quad(a, b, c, d, (V[a] + V[c]).GetSafeNormal());
				}
			// the rim: the lid's edge, facing back along -X
			const int32 Base = V.Num();
			for (int32 s = 0; s <= Segs; ++s)
			{
				const float Ph = 2.f * PI * s / Segs;
				const FVector Rd(0.f, FMath::Cos(Ph), FMath::Sin(Ph));
				V.Add(Rd * R); N.Add(FVector(-1, 0, 0)); UV.Add(FVector2D(0, 0)); Col.Add(FLinearColor::White);
				V.Add(Rd * Rin); N.Add(FVector(-1, 0, 0)); UV.Add(FVector2D(0, 0)); Col.Add(FLinearColor::White);
			}
			for (int32 s = 0; s < Segs; ++s)
			{
				const int32 a = Base + s * 2, b = a + 1, c = a + 3, d = a + 2;
				Quad(a, b, c, d, FVector(-1, 0, 0));
			}
			Lid->CreateMeshSection_LinearColor(0, V, Tri, N, UV, Col, TArray<FProcMeshTangent>(), false);
			Lid->SetMaterial(0, NS::Flat(this, E.LidColor, 0.62f));
			Lid->SetRelativeRotation(FRotator(E.Lid * 150.f, 0.f, 0.f));
		}
		Lids.Add(Lid);
		LidRest.Add(E.Lid);
		++i;
	}
	NextBlink = FMath::FRandRange(1.5f, 5.f);
}

float ANSSupervisor::HeadTop() const
{
	return (Disguise ? Disguise->Height : 150.f) * Scale;
}

void ANSSupervisor::UpdateEyes(float Dt)
{
	if (EyePivots.Num() == 0) return;
	// what to look at: whoever caught their attention, what they're watching, the janitor if close, else ahead
	FVector Target = GetActorLocation() + GetActorForwardVector() * 600.f + FVector(0, 0, 140.f);
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (Alert > 0.f && Watch.IsValid()) Target = Cam ? Cam->GetCameraLocation() : Watch->GetActorLocation();
	else if (HoldT > 0.f) Target = HoldLook;
	else if (Cam)
	{
		const FVector To = Cam->GetCameraLocation() - GetActorLocation();
		if (To.Size2D() < 750.f && FVector::DotProduct(To.GetSafeNormal2D(), GetActorForwardVector()) > 0.1f) Target = Cam->GetCameraLocation();
	}
	SaccadeT -= Dt;
	if (SaccadeT <= 0.f) { SaccadeT = FMath::FRandRange(0.6f, 2.4f); Saccade = FMath::VRand() * FMath::FRandRange(5.f, 30.f); }
	Target += Saccade;
	const FTransform Head = Driver->GetSocketTransform(TEXT("head"));
	for (int32 i = 0; i < EyePivots.Num(); ++i)
	{
		USceneComponent* Pv = EyePivots[i];
		const FVector Dir = Head.InverseTransformVectorNoScale(Target - Pv->GetComponentLocation()).GetSafeNormal();
		const FVector RestF = EyeRest[i].GetForwardVector();
		const FVector RestU = EyeRest[i].GetUpVector();
		// clamp to what an eyeball can do
		const float Ang = FMath::Acos(FMath::Clamp(FVector::DotProduct(Dir, RestF), -1.f, 1.f));
		const float MaxA = FMath::DegreesToRadians(34.f);
		FVector D = Ang > MaxA ? FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(RestF, Dir), MaxA / Ang).RotateVector(RestF) : Dir;
		D = FQuat(RestU, FMath::DegreesToRadians(EyeWonk[i])).RotateVector(D);
		const FQuat Want = FRotationMatrix::MakeFromXZ(D, RestU).ToQuat();
		EyeNow[i] = FQuat::Slerp(EyeNow[i], Want, FMath::Min(1.f, Dt * 14.f));
		Pv->SetRelativeRotation(EyeNow[i]);
	}
	// blink
	NextBlink -= Dt;
	if (NextBlink <= 0.f) { BlinkT = 0.16f; NextBlink = FMath::FRandRange(1.8f, 5.5f) * (FMath::FRand() < 0.15f ? 0.15f : 1.f); }
	BlinkT = FMath::Max(0.f, BlinkT - Dt);
	const float Open = BlinkT > 0.f ? FMath::Abs(BlinkT / 0.08f - 1.f) : 1.f;       // 1 open .. 0 shut .. 1 open
	for (int32 i = 0; i < EyePivots.Num(); ++i)
	{
		if (Lids.IsValidIndex(i) && Lids[i]) Lids[i]->SetRelativeRotation(FRotator(LidRest[i] * 150.f * Open, 0.f, 0.f));
		else EyePivots[i]->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(0.08f, Open)));   // no lid: squash the ball
	}
}

void ANSSupervisor::PrepareForPhoto()
{
	if (TrueForm && TrueForm->bOnDemand && !bHuman && !Alien.IsEmpty()) TrueForm->Skin();
}

void ANSSupervisor::SetDisguiseVisible(bool bOn)
{
	if (bHuman || Alien.IsEmpty()) return;     // nothing underneath: Gus is just Gus
	Disguise->SetVisibility(bOn);
	for (UStaticMeshComponent* C : EyeParts) C->SetVisibility(bOn);
	for (UProceduralMeshComponent* L : Lids) if (L) L->SetVisibility(bOn);
	if (!bHuman && !Alien.IsEmpty())
	{
		TrueForm->bVisibleInSceneCaptureOnly = bOn;
		TrueForm->bOnDemand = bOn;
		TrueForm->MarkRenderStateDirty();
		TrueForm->SyncRigid();
	}
}

void ANSSupervisor::StandAt(const FVector& P, const FVector& LookAtPoint)
{
	ScriptStop();
	ForgetRoute();
	FollowLeader = nullptr;
	SetActorLocation(P);
	SetActorRotation(FRotator(0, (LookAtPoint - P).Rotation().Yaw, 0));
	Hold(9999.f, LookAtPoint);
	Speed = 0.f;
}

FString ANSSupervisor::VoiceId() const
{
	return NSVoice::VoiceFor(DisplayName, Body);
}

void ANSSupervisor::Say(const FString& Line, float Secs)
{
	// (Dec 31) out loud, in their own voice from where their head is; no words floating over it any more (the subtitle
	// at the bottom stays). Only heard from your own floor.
	if (UAudioComponent* Old = VoiceComp.Get()) Old->Stop();
	const APawn* Jv = UGameplayStatics::GetPlayerPawn(this, 0);
	if (Jv && FMath::Abs(Jv->GetActorLocation().Z - 92.f - GetActorLocation().Z) < 450.f)
	{
		UAudioComponent* A = nullptr;
		const float Len = NSVoice::Speak(this, VoiceId(), Line, Bark, 1.f, 2200.f, &A);
		VoiceComp = A;
		if (Len > 0.f) Secs = FMath::Max(Secs, Len + 0.3f);
	}
	Bark->SetText(FText::GetEmpty());
	BarkT = Secs;
	// someone close by already talking: stack this line above theirs rather than over it
	bool bBusy = false;
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It && !bBusy; ++It)
		bBusy = *It != this && It->BarkT > 0.f && FVector::Dist2D(It->GetActorLocation(), GetActorLocation()) < 260.f && FMath::Abs(It->GetActorLocation().Z - GetActorLocation().Z) < 200.f;
	Bark->SetRelativeLocation(FVector(0, 0, HeadTop() + 22.f + (bBusy ? 34.f : 0.f)));
	// near enough to hear: a subtitle too (the words over their head get small across the floor), unless something
	// you're overhearing has the subtitle
	UNSQuests* Q = UNSQuests::Get(this);
	const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
	if (Q && J && Q->SubT <= 0.f && !DisplayName.IsEmpty() && FVector::Dist2D(J->GetActorLocation(), GetActorLocation()) < 1500.f
		&& FMath::Abs(J->GetActorLocation().Z - 92.f - GetActorLocation().Z) < 400.f)
		Q->Subtitle(DisplayName, Line, Secs);
}

void ANSSupervisor::OnPhotographed(AActor* By)
{
	if (bGrabbed || bFalling) return;
	// snapped from somewhere they can't see (a vent, a locker): they only see the flash
	if (const ANSCharacter* J = Cast<ANSCharacter>(By); J && J->IsHiddenFromGuards())
	{
		Say(TEXT("...hm? Lightning?"), 2.5f);
		return;
	}
	Watch = By;
	Alert = 3.5f;
	static const TCHAR* Boss[] = { TEXT("No photos on the floor, custodian!"), TEXT("Hm? Is that a camera?"), TEXT("Delete that. Now.") };
	static const TCHAR* Crew[] = { TEXT("Hey! What's the flash for?"), TEXT("...did you just take my picture?"), TEXT("Back to work, mop boy.") };
	Say((bBoss ? Boss : Crew)[FMath::RandRange(0, 2)]);
}

void ANSSupervisor::ChaseTo(const FVector& P, float InSpeed)
{
	// (only a new goal once it's moved a bit: every new goal is a new path)
	if (!bChasing || FVector::Dist2D(P, ChaseGoal) > 60.f) ChaseGoal = FVector(P.X, P.Y, GetActorLocation().Z);
	ChaseSpeed = InSpeed;
	if (!bChasing) { bScripted = false; ScriptPath.Reset(); HoldT = 0.f; Pause = 0.f; Alert = 0.f; bInvestigating = false; ForgetRoute(); }
	bChasing = true;
}

void ANSSupervisor::ChaseStop()
{
	if (!bChasing) return;
	bChasing = false;
	ForgetRoute();
}

void ANSSupervisor::ScriptGo(const TArray<FVector>& Path, float InSpeed, bool bStraight)
{
	ScriptPath = Path;
	ScriptIdx = 0;
	ScriptSpeed = InSpeed;
	bScriptStraight = bStraight;
	bScripted = Path.Num() > 0;
	Pause = 0.f;
	ForgetRoute();
}

// --------------------------------------------------------------------------------------------- getting about
/** The navmesh is generated when the level starts (Config/DefaultEngine.ini: RuntimeGeneration=Dynamic, the levels
 *  have a NavMeshBoundsVolume and no saved navmesh). The first path anyone asks for waits for it to be done. */
static UNavigationSystemV1* ReadyNav(UWorld* W)
{
	UNavigationSystemV1* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(W);
	ANavigationData* Data = Nav ? Nav->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) : nullptr;
	if (!Data) return nullptr;
	static TWeakObjectPtr<UWorld> GWaited;
	if (GWaited.Get() != W)
	{
		GWaited = W;
		const double T0 = FPlatformTime::Seconds();
		if (Nav->IsNavigationBuildInProgress()) Data->EnsureBuildCompletion();
		const ARecastNavMesh* Recast = Cast<ARecastNavMesh>(Data);
		UE_LOG(LogNightShift, Log, TEXT("navmesh ready: %d tiles (waited %.2f s)"), Recast ? Recast->GetNumActiveTiles() : -1, FPlatformTime::Seconds() - T0);
	}
	return Nav;
}

void ANSSupervisor::PlanRoute(const FVector& Goal, bool bStraight)
{
	Route.Reset();
	RouteIdx = 0;
	RouteGoal = Goal;
	bRouteStraight = bStraight;
	bRouteFallback = false;
	if (!bStraight && FVector::Dist2D(GetActorLocation(), Goal) > 25.f)
	{
		UNavigationPath* P = ReadyNav(GetWorld()) ? UNavigationSystemV1::FindPathToLocationSynchronously(this, GetActorLocation(), Goal, this) : nullptr;
		// a path that stops well short means there's no way there (a goal just off the navmesh, inside a chair, ends
		// at the closest spot to it: that's fine)
		if (P && P->IsValid() && P->PathPoints.Num() > 1 && (!P->IsPartial() || FVector::Dist2D(P->PathPoints.Last(), Goal) < 120.f))
		{
			// the first point is where they're standing
			for (int32 i = 1; i < P->PathPoints.Num(); ++i) Route.Add(P->PathPoints[i]);
			return;
		}
	}
	// no path (or none wanted): straight there; if a path was wanted, look again in a moment
	if (!bStraight && FVector::Dist2D(GetActorLocation(), Goal) > 25.f) UE_LOG(LogNightShift, Log, TEXT("%s: no path from %s to %s, walking straight"), *DisplayName, *GetActorLocation().ToCompactString(), *Goal.ToCompactString());
	Route.Add(Goal);
	bRouteFallback = !bStraight && FVector::Dist2D(GetActorLocation(), Goal) > 25.f;
	RouteRetry = 1.f;
}

bool ANSSupervisor::Steer(const FVector& Goal, float MaxSpeed, bool bStraight, bool bEaseIn, float Dt, float& WantYaw, float& WantSpeed)
{
	if (!RouteGoal.Equals(Goal, 1.f) || bRouteStraight != bStraight) PlanRoute(Goal, bStraight);
	else if (bRouteFallback && (RouteRetry -= Dt) <= 0.f) PlanRoute(Goal, false);
	while (RouteIdx < Route.Num())
	{
		FVector To = Route[RouteIdx] - GetActorLocation();
		To.Z = 0.f;
		const bool bLast = RouteIdx == Route.Num() - 1;
		// corners on the way only need passing near; the end needs reaching
		if (To.Size() < (bLast ? 25.f : 40.f)) { ++RouteIdx; continue; }
		WantYaw = To.Rotation().Yaw;
		// slow down for the end, and don't stride off while still facing away
		const float Facing = FVector::DotProduct(GetActorForwardVector(), To.GetSafeNormal());
		WantSpeed = MaxSpeed * FMath::Clamp((Facing - 0.2f) / 0.6f, 0.f, 1.f) * (bLast && bEaseIn ? FMath::Clamp(To.Size() / 60.f, 0.35f, 1.f) : 1.f);
		return false;
	}
	ForgetRoute();      // there: the next goal (even the same one again) is planned from here
	return true;
}

static bool MovesAbout(const AActor* A)
{
	// (the janitor isn't one of these: a follower slides round him, never through him)
	const APawn* P = Cast<APawn>(A);
	return A && ((P && !P->IsPlayerControlled()) || A->IsA<ANSSupervisor>() || A->IsA<ANSCow>() || A->IsA<ANSDoor>() || A->IsA<ANSPickup>() || A->IsA<ANSTapeLight>());
}

void ANSSupervisor::MoveSwept(const FVector& Delta)
{
	// a capsule from knee height up (it steps over cables and floor drains), against the world: equipment, walls,
	// furniture. Other people, cows, the janitor and doors don't stop them (they'd only get stuck on each other).
	static const float Lift = 100.f;
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(30.f, 80.f);
	FCollisionQueryParams Q(TEXT("NSFollow"), false, this);
	FVector Pos = GetActorLocation();
	FVector Left(Delta.X, Delta.Y, 0.f);
	for (int32 Pass = 0; Pass < 3 && Left.SizeSquared() > 0.0001f; ++Pass)
	{
		const FVector From = Pos + FVector(0, 0, Lift);
		FHitResult H;
		bool bHit = false;
		for (int32 Try = 0; Try < 8; ++Try)
		{
			bHit = GetWorld()->SweepSingleByChannel(H, From, From + Left, FQuat::Identity, ECC_Pawn, Shape, Q);
			if (!bHit || !MovesAbout(H.GetActor())) break;
			Q.AddIgnoredActor(H.GetActor());
			bHit = false;
		}
		if (!bHit) { Pos += Left; break; }
		FVector N(H.Normal.X, H.Normal.Y, 0.f);
		if (!N.Normalize()) break;
		if (H.bStartPenetrating)
		{
			// already in something: ease out of it, then try again
			Pos += N * FMath::Min(H.PenetrationDepth + 0.5f, 6.f);
			continue;
		}
		// up to it, then slide along it with what's left
		Pos = FVector(H.Location.X, H.Location.Y, Pos.Z) + N * 0.25f;
		Left *= 1.f - H.Time;
		Left -= N * FVector::DotProduct(Left, N);
	}
	SetActorLocation(Pos);
}

bool ANSSupervisor::Investigate(const FVector& P)
{
	if (bScripted || bInvestigating || HoldT > 0.f || IsGrabbed() || FollowLeader || bGus || Alert > 0.f) return false;
	FVector Stand = P + ((GetActorLocation() - P) * FVector(1, 1, 0)).GetSafeNormal() * 140.f;
	Stand.Z = GetActorLocation().Z;
	ScriptGo({ Stand }, WalkSpeed * 1.1f);
	bInvestigating = true;
	InvestigateAt = P;
	static const TCHAR* Lines[] = { TEXT("Hm? Who left a light on?"), TEXT("What's this doing here?"), TEXT("...hello?") };
	Say(Lines[FMath::RandRange(0, 2)], 2.5f);
	return true;
}

void ANSSupervisor::ClawGrab()
{
	bGrabbed = true;
	bScripted = false;
	ForgetRoute();
	HoldT = 0.f;
	Capsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	static const TCHAR* Yells[] = { TEXT("WHOA! HEY! PUT ME DOWN!"), TEXT("I'M NOT A COW! I'M NOT A COW!") };
	Say(Yells[FMath::RandRange(0, 1)], 6.f);
	NS::Play(this, TEXT("S_MooPanic"), GetActorLocation() + FVector(0, 0, 160), 0.6f, 1.6f, 4000.f);
}

void ANSSupervisor::ClawDrop(ANSGrinder* Into)
{
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	bGrabbed = false;
	bFalling = true;
	FallInto = Into;
	FallVel = FVector(0, 0, 80.f);
	Say(TEXT("noooooo..."), 3.f);
}

FText ANSSupervisor::GetPrompt(ANSCharacter*) const
{
	return NSLOCTEXT("NS", "RPS", "Settle it: rock, paper, scissors");
}

bool ANSSupervisor::CanInteract(ANSCharacter*) const
{
	const UNSStory* S = UNSStory::Get(this);
	return bGus && S && S->Stage == ENSStage::RockPaper;
}

void ANSSupervisor::Interact(ANSCharacter* By)
{
	if (APlayerController* PC = By ? Cast<APlayerController>(By->GetController()) : nullptr)
	{
		PC->ConsoleCommand(TEXT("ns.Rps"), true);
	}
}

void ANSSupervisor::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	if (bTreadmill)
	{
		// walking on the spot (model shots): the legs go, the body stays
		Speed = FMath::FInterpTo(Speed, TreadmillSpeed, Dt, 3.f);
		if (Anim) { Anim->Speed = Speed / FMath::Max(0.5f, Scale); Anim->LookYaw = 0.f; Anim->LookPitch = 0.f; }
		UpdateEyes(Dt);
		return;
	}
	float WantSpeed = 0.f;
	float WantYaw = GetActorRotation().Yaw;
	bool bSwept = false;          // following someone: slide along what's in the way
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);

	if (bGrabbed || bFalling)
	{
		// dangling from the claw: legs run on thin air, a slow helpless spin
		if (bFalling)
		{
			FallVel.Z -= 1400.f * Dt;
			AddActorWorldOffset(FallVel * Dt);
			if (FallInto.IsValid() && GetActorLocation().Z + 60.f < FallInto->EatZ()) { FallInto->Eat(this); return; }
			if (GetActorLocation().Z < -500.f) { Destroy(); return; }
		}
		AddActorWorldRotation(FRotator(0, 70.f * Dt, 0));
		if (Anim) { Anim->Speed = 560.f; Anim->LookYaw = FMath::Sin(T * 6.f) * 50.f; Anim->LookPitch = 20.f; }
	}
	else
	{
		if (bChasing)
		{
			// after the janitor: flat out along the navmesh; there, face where they were
			if (Steer(ChaseGoal, ChaseSpeed, false, false, Dt, WantYaw, WantSpeed))
			{
				WantSpeed = 0.f;
				if (Player) WantYaw = (Player->GetActorLocation() - GetActorLocation()).Rotation().Yaw;
			}
		}
		else if (Alert > 0.f && Watch.IsValid())
		{
			Alert -= Dt;
			WantYaw = (Watch->GetActorLocation() - GetActorLocation()).Rotation().Yaw;
		}
		else if (HoldT > 0.f)
		{
			HoldT -= Dt;
			WantYaw = (HoldLook - GetActorLocation()).Rotation().Yaw;
		}
		else if (bInvestigating && !bScripted)
		{
			bInvestigating = false;
			Hold(4.5f, InvestigateAt);
			static const TCHAR* Huh[] = { TEXT("Duct tape. Of course."), TEXT("Strange. Very strange."), TEXT("I'll report this.") };
			Say(Huh[FMath::RandRange(0, 2)], 3.f);
		}
		else if (bScripted)
		{
			const bool bLast = ScriptIdx == ScriptPath.Num() - 1;
			if (Steer(ScriptPath[ScriptIdx], ScriptSpeed, bScriptStraight, bLast, Dt, WantYaw, WantSpeed))
			{
				if (++ScriptIdx >= ScriptPath.Num()) bScripted = false;
			}
		}
		else if (FollowLeader && !FollowLeader->IsGrabbed())
		{
			const FVector Want = FollowLeader->GetActorTransform().TransformPosition(FollowOffset);
			FVector To = Want - GetActorLocation();
			To.Z = 0.f;
			bSwept = true;
			// couldn't get to the spot beside the leader (a chair's in it): wait here until the leader moves on
			if (bFollowParked && FVector::Dist2D(Want, FollowParkedAt) > 150.f) { bFollowParked = false; FollowNavT = 8.f; }
			FollowNavT = FMath::Max(0.f, FollowNavT - Dt);
			if (bFollowParked) WantYaw = (FollowLeader->GetActorLocation() - GetActorLocation()).Rotation().Yaw;
			else if (FollowNavT > 0.f && To.Size() > 45.f)
			{
				// round whatever stopped them, along the navmesh (the goal snapped to a 50 cm grid so it isn't re-planned every frame)
				bSwept = false;
				const FVector Snap(FMath::GridSnap(Want.X, 50.f), FMath::GridSnap(Want.Y, 50.f), GetActorLocation().Z);
				Steer(Snap, WalkSpeed * 1.15f, false, true, Dt, WantYaw, WantSpeed);
			}
			else if (To.Size() > 45.f)
			{
				WantYaw = To.Rotation().Yaw;
				const float Facing = FVector::DotProduct(GetActorForwardVector(), To.GetSafeNormal());
				WantSpeed = FMath::Min(WalkSpeed * 1.15f, To.Size() * 1.6f) * FMath::Clamp((Facing - 0.2f) / 0.6f, 0.f, 1.f);
			}
			else
			{
				WantYaw = FollowLeader->GetActorRotation().Yaw;
			}
		}
		else if (Pause > 0.f)
		{
			Pause -= Dt;
			if (!PauseLookAt.IsNearlyZero()) WantYaw = (PauseLookAt - GetActorLocation()).Rotation().Yaw;
			else if (!PauseFaceDir.IsNearlyZero()) WantYaw = PauseFaceDir.Rotation().Yaw;
		}
		else if (Waypoints.Num() > 0)
		{
			if (Steer(Waypoints[Next % Waypoints.Num()], WalkSpeed, false, true, Dt, WantYaw, WantSpeed))
			{
				Next = (Next + 1) % Waypoints.Num();
				Pause = FMath::FRandRange(PauseMin, PauseMax);
			}
		}
		// personal space: nobody walks through the janitor; they wait (and say so)
		ExcuseT = FMath::Max(0.f, ExcuseT - Dt);
		if (const APawn* Jp = UGameplayStatics::GetPlayerPawn(this, 0); Jp && WantSpeed > 0.f && !(bScripted && bScriptStraight) && !bChasing && !bChaseOwned)
		{
			const FVector D = (Jp->GetActorLocation() - GetActorLocation()) * FVector(1, 1, 0);
			const float Dj = D.Size();
			const bool bLevel = FMath::Abs(Jp->GetActorLocation().Z - 92.f - GetActorLocation().Z) < 150.f;
			if (bLevel && Dj < 140.f && FVector::DotProduct(GetActorForwardVector(), D) / FMath::Max(Dj, 1.f) > 0.35f)
			{
				BlockedT += Dt;
				if (!(bScripted && BlockedT > 2.2f)) WantSpeed = 0.f;     // someone on a job (Gus) squeezes past in the end
				if (BlockedT > 1.2f && ExcuseT <= 0.f && !bGuard) { Say(bBoss ? TEXT("Out of my way, custodian.") : bGus ? TEXT("'Scuse me, pal.") : TEXT("Excuse me."), 2.5f); ExcuseT = 8.f; }
			}
			else BlockedT = 0.f;
		}
		// accelerate like a person, turn like one (faster when standing; running after someone, sharper)
		Speed = FMath::FInterpTo(Speed, WantSpeed, Dt, WantSpeed > Speed ? (bChasing ? 3.2f : 2.5f) : 4.f);
		const float TurnRate = bChasing ? 7.f : Speed > 40.f ? 2.6f : 4.5f;
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0, WantYaw, 0), Dt, TurnRate));
		const FVector Was = GetActorLocation();
		if (bSwept) MoveSwept(GetActorForwardVector() * Speed * Dt);
		else SetActorLocation(GetActorLocation() + GetActorForwardVector() * Speed * Dt);
		const float Moved = Dt > 0.f ? FMath::Min(FVector::Dist2D(Was, GetActorLocation()) / Dt, Speed * 1.2f + 10.f) : 0.f;
		ActualSpeed = FMath::FInterpTo(ActualSpeed, Moved, Dt, 10.f);
		if (Speed > 50.f && Moved < Speed * 0.3f && !bChasing) StuckT += Dt;
		else StuckT = FMath::Max(0.f, StuckT - Dt * 2.f);
		if (StuckT > 1.f) Unstick();

		// where the eyes go: whatever they're holding to watch, the janitor if close and in front, else a look-around
		float WantLook = 0.f;
		auto LookTo = [&](const FVector& P) {
			const float Rel = FRotator::NormalizeAxis((P - GetActorLocation()).Rotation().Yaw - GetActorRotation().Yaw);
			return FMath::Clamp(-Rel, -70.f, 70.f);      // + = their left (UE yaw + is to the right)
		};
		if (HoldT > 0.f) WantLook = LookTo(HoldLook);
		else if (Player)
		{
			const FVector To = Player->GetActorLocation() - GetActorLocation();
			const float Rel = FRotator::NormalizeAxis(To.Rotation().Yaw - GetActorRotation().Yaw);
			if (To.Size2D() < 650.f && FMath::Abs(To.Z) < 300.f && FMath::Abs(Rel) < 100.f) WantLook = LookTo(Player->GetActorLocation());
		}
		if (WantLook == 0.f && Speed < 30.f && Alert <= 0.f && HoldT <= 0.f)
		{
			LookAroundT -= Dt;
			if (LookAroundT <= 0.f) { LookAround = FMath::FRandRange(-45.f, 45.f); LookAroundT = FMath::FRandRange(1.5f, 3.5f); }
			WantLook = LookAround;
		}
		Look = FMath::FInterpTo(Look, WantLook, Dt, 3.f);
		LookP = FMath::FInterpTo(LookP, HoldT > 0.f ? -8.f : 0.f, Dt, 3.f);
		if (Anim)
		{
			Anim->Speed = FMath::Min(Speed, ActualSpeed + 15.f) / FMath::Max(0.5f, Scale);    // (legs go as fast as they really move)
			Anim->LookYaw = Look;
			// talking: a little nod in time with the words
			Anim->LookPitch = LookP + (BarkT > 0.f ? FMath::Sin(T * 13.f) * 3.f : 0.f);
		}
	}

	TickGuard(Dt);
	UpdateEyes(Dt);
	BarkT -= Dt;
	if (BarkT <= 0.f) Bark->SetText(FText::GetEmpty());
	else if (APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		const FVector To = Cam->GetCameraLocation() - Bark->GetComponentLocation();
		Bark->SetWorldRotation(FRotator(0, To.Rotation().Yaw, 0));
		// keep it readable from across the floor
		// (through a zoomed lens everything's bigger on screen: keep the words the same size)
		const float Zoom = FMath::Clamp(Cam->GetFOVAngle() / 88.f, 0.15f, 1.f);
		Bark->SetWorldSize(FMath::Clamp(To.Size() / 50.f * Zoom, 6.f, 48.f));
	}
}

void ANSSupervisor::Unstick()
{
	// walking into something and getting nowhere for a second: give that goal up
	StuckT = 0.f;
	Speed = 0.f;
	if (FollowLeader && !bScripted && FollowNavT <= 0.f)
	{
		// first try going round by the navmesh; stuck even then, wait for the leader to move on
		FollowNavT = 8.f;
	}
	else if (FollowLeader && !bScripted)
	{
		FollowNavT = 0.f;
		bFollowParked = true;
		FollowParkedAt = FollowLeader->GetActorTransform().TransformPosition(FollowOffset);
	}
	else if (bScripted)
	{
		if (++ScriptIdx >= ScriptPath.Num()) bScripted = false;
		ForgetRoute();
	}
	else if (Waypoints.Num() > 0)
	{
		Next = (Next + 1) % Waypoints.Num();
		Pause = FMath::FRandRange(PauseMin, PauseMax);
		ForgetRoute();
	}
	UE_LOG(LogNightShift, Log, TEXT("%s: stuck at %s, gave up on that spot"), *DisplayName, *GetActorLocation().ToCompactString());
}

// ============================================================================================ guarding
FVector ANSSupervisor::EyePoint() const
{
	return GetActorLocation() + FVector(0, 0, HeadTop() * 0.85f);
}

FVector ANSSupervisor::GazeDir() const
{
	// the body's facing turned by where the head is looking (+Look = their left)
	return FRotator(0, GetActorRotation().Yaw - Look, 0).Vector();
}

void ANSSupervisor::Notice(const FVector& At, float Amount)
{
	if (!bGuard) return;
	Suspicion = FMath::Clamp(Suspicion + Amount, 0.f, 1.f);
	LastSeen = At;
	SinceSeen = 0.f;
}

void ANSSupervisor::PlaceAt(const FVector& P, float Yaw)
{
	ScriptStop();
	HoldT = 0.f;
	Pause = 0.f;
	Speed = 0.f;
	SetActorLocationAndRotation(FVector(P.X, P.Y, GetActorLocation().Z), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
}

void ANSSupervisor::CalmDown()
{
	Suspicion = 0.f;
	Wary = 0;
	SinceSeen = 99.f;
	ScriptStop();
	HoldT = 0.f;
}

void ANSSupervisor::TickGuard(float Dt)
{
	if (!bGuard || IsGrabbed()) return;
	if (bTorch && TorchBeam) TorchBeam->SetWorldRotation(FRotator(-13.f, GetActorRotation().Yaw - Look * 0.8f, 0));
	if (bChaseOwned) return;     // (a chase is running them: it does the seeing)
	ANSMission* M = ANSMission::Get(this);
	if (!M) return;
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));

	// can they see you? A cone in front of their face, clear line of sight, closer and more central = faster;
	// crouching halves it; right behind them they hear you anyway
	float Vis = 0.f;
	// (a flashlight in the dark gives you away: seen from further, and quicker)
	const bool bLit = J && J->IsTorchOn();
	const float Range = SightRange * (bLit ? 1.4f : 1.f);
	if (J && M->CanBeSeen(J))
	{
		const FVector Eye = EyePoint();
		const FVector Tgt = J->GetActorLocation() + FVector(0, 0, J->bIsCrouched ? 10.f : 45.f);
		const FVector To = Tgt - Eye;
		const float D = To.Size();
		if (D < Range)
		{
			const float Cos = FVector::DotProduct(GazeDir(), To.GetSafeNormal2D());
			const float Edge = FMath::Cos(FMath::DegreesToRadians(SightAngle));
			const bool bClose = FVector::Dist2D(Tgt, Eye) < 160.f;
			if (Cos > Edge || bClose)
			{
				FHitResult H;
				FCollisionQueryParams QP(TEXT("NSGuardLOS"), false, this);
				QP.AddIgnoredActor(J);
				if (!GetWorld()->LineTraceSingleByChannel(H, Eye, Tgt, ECC_Visibility, QP))
				{
					const float Centre = Cos > Edge ? FMath::Clamp((Cos - Edge) / (1.f - Edge) * 1.6f, 0.35f, 1.f) : 0.f;
					Vis = FMath::Pow(1.f - D / Range, 0.6f) * Centre * (J->bIsCrouched ? 0.5f : 1.f) * (bLit ? 1.5f : 1.f);
					if (bClose) Vis = FMath::Max(Vis, J->bIsCrouched ? 0.25f : 0.6f);
				}
			}
		}
	}
	// the janitor is the disguise (Dec 24): mopping, some way off, they take you for the night cleaner. They glance
	// ("Hm?") but it goes no further than that; up close, or if they'd already spotted you sneaking, it doesn't help
	const float SusBefore = Suspicion;
	const bool bCover = Vis > 0.f && J && J->IsLookingBusy() && FVector::Dist2D(J->GetActorLocation(), GetActorLocation()) > 320.f;
	if (bCover)
	{
		Vis *= 0.25f;
		if (!bSawCleaner && Suspicion < 0.3f)
		{
			bSawCleaner = true;
			static const TCHAR* Lines[] = { TEXT("Oh. The cleaner."), TEXT("Night cleaner. Carry on."), TEXT("...just the janitor.") };
			Say(Lines[FMath::RandRange(0, 2)], 2.2f);
		}
	}
	// running is loud: near enough, they hear you and turn to look
	if (Vis <= 0.f && J && M->CanBeSeen(J) && J->IsNoisy() && FVector::Dist2D(J->GetActorLocation(), GetActorLocation()) < 700.f)
	{
		Suspicion += Dt * 0.35f;
		LastSeen = J->GetActorLocation();
		SinceSeen = 0.f;
	}
	// the beam: they can't see you, but they can see where your light's landing (and they come to see who's there)
	FVector Spot;
	if (Vis <= 0.f && bLit && M->CanBeSeen(J) && J->TorchSpot(Spot))
	{
		const FVector Eye = EyePoint();
		const FVector To = Spot - Eye;
		const float D = To.Size();
		if (D < 1600.f && FVector::DotProduct(GazeDir(), To.GetSafeNormal2D()) > FMath::Cos(FMath::DegreesToRadians(SightAngle + 10.f)))
		{
			FHitResult H;
			FCollisionQueryParams QP(TEXT("NSBeamLOS"), false, this);
			QP.AddIgnoredActor(J);
			if (!GetWorld()->LineTraceSingleByChannel(H, Eye, Spot, ECC_Visibility, QP) || H.Distance > D - 25.f)
			{
				Suspicion += Dt * 0.22f * (1.f + 0.12f * UNSCarry::HeatOf(this));
				LastSeen = Spot;
				SinceSeen = 0.f;
				if (Wary == 0 && Suspicion > 0.18f && ExcuseT <= 0.f) { Say(TEXT("Who's got a light on in here?"), 2.5f); ExcuseT = 6.f; }
			}
		}
	}
	const float HeatK = 1.f + 0.12f * UNSCarry::HeatOf(this); // (the more they've noticed you before, the quicker)
	if (Vis > 0.f)
	{
		Suspicion += Dt * (0.12f + 0.75f * Vis) * HeatK; // ~1.5 s to catch you head-on at 5 m, ~2.3 s at 10 m (no heat)
		LastSeen = J->GetActorLocation();
		SinceSeen = 0.f;
	}
	else
	{
		SinceSeen += Dt;
		if (SinceSeen > 2.f) Suspicion -= Dt * 0.16f;
	}
	Suspicion = FMath::Clamp(Suspicion, 0.f, 1.f);
	if (bCover) Suspicion = FMath::Min(Suspicion, FMath::Max(SusBefore, 0.45f));

	// (Dec 31) seen close up: no meter, you're caught. Further off the meter fills (above).
	if (Vis > 0.f && !bCover && J && FVector::Dist2D(J->GetActorLocation(), GetActorLocation()) < (J->bIsCrouched ? 230.f : 330.f)) Suspicion = 1.f;
	if (Suspicion >= 1.f) { M->Caught(this); return; }
	PathT -= Dt;
	// seen at all (not just the cleaner going about his business), or heard enough: a beat to react, then they come to
	// where they last saw you and look round a while before going back to their rounds
	if ((Vis > 0.f && !bCover) || Suspicion > 0.22f)
	{
		if (Wary == 0)
		{
			Wary = 1;
			static const TCHAR* Lines[] = { TEXT("Hm?"), TEXT("...?"), TEXT("Huh?") };
			Say(Lines[FMath::RandRange(0, 2)], 2.f);
			Hold(0.9f, LastSeen);
		}
		else if (Wary == 2 && SearchT > 0.f) SearchT = 0.f;      // seen again while looking: start the look-round over
	}
	if (Wary == 1 && HoldT <= 0.f)
	{
		Wary = 2;
		SearchT = 0.f;
		PathT = 0.f;
		UE_LOG(LogNightShift, Log, TEXT("guard %s: coming to look at %s (suspicion %.2f)"), *DisplayName, *LastSeen.ToCompactString(), Suspicion);
		if (Suspicion > 0.45f)
		{
			static const TCHAR* Lines[] = { TEXT("Who's there?!"), TEXT("Hey! Somebody back there?"), TEXT("I see you...") };
			Say(Lines[FMath::RandRange(0, 2)], 2.5f);
			NS::Play(this, TEXT("S_Boop"), EyePoint(), 0.5f, 1.4f, 2000.f);
		}
	}
	if (Wary == 2)
	{
		// come and look: walk to where they last saw you (stopping short), then stand and stare a while
		const bool bFresh = SinceSeen < 0.5f;
		if (PathT <= 0.f && (bFresh || (ScriptDone() && SearchT <= 0.f && FVector::Dist2D(GetActorLocation(), LastSeen) > 140.f)))
		{
			PathT = 0.6f;
			FVector Stand = LastSeen + (GetActorLocation() - LastSeen).GetSafeNormal2D() * 60.f;
			Stand.Z = GetActorLocation().Z;
			HoldT = 0.f;
			ScriptGo({ Stand }, WalkSpeed * 1.45f);
		}
		else if (ScriptDone() && !bFresh)
		{
			// there: look this way and that for a while
			SearchT += Dt;
			if (HoldT <= 0.f && SearchT < 6.5f)
			{
				const float A = FMath::FRandRange(0.f, 2.f * PI);
				Hold(1.9f, GetActorLocation() + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * 400.f);
			}
			if (SearchT >= 6.5f)
			{
				static const TCHAR* Lines[] = { TEXT("...must've been the pipes."), TEXT("Hm. Rats, probably."), TEXT("Nobody. Back to it.") };
				Say(Lines[FMath::RandRange(0, 2)], 2.5f);
				UE_LOG(LogNightShift, Log, TEXT("guard %s: looked round at %s, back to the rounds"), *DisplayName, *GetActorLocation().ToCompactString());
				Wary = 0;
				SearchT = 0.f;
				HoldT = 0.f;
				Suspicion = FMath::Min(Suspicion, 0.1f);
				ScriptStop();
			}
		}
	}
}

// ============================================================================================ the opening scene
ANSScene::ANSScene()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ANSScene::Start()
{
	if (Step != ENSSceneStep::Idle || !Gus) return;
	if (Pens) Stall = Pens->ReserveStall(StallRow, StallCol);
	Gus->Say(TEXT("Ha! Mop's in the corner, pal. I got Bessie."), 4.f);
	// out the closet door, down the aisle, to the cow
	const FVector C = Cow ? Cow->GetActorLocation() : FVector(2700, -150, 0);
	Gus->ScriptGo({ FVector(800, 1300, 0), FVector(900, 900, 0), FVector(1500, 450, 0), C + FVector(-160, 90, 0) }, 190.f);
	Go(ENSSceneStep::GusToCow);
}

bool ANSScene::Watching(const AActor* J) const
{
	return J && Gus && J->GetActorLocation().Y < 1390.f && FMath::Abs(J->GetActorLocation().Z - 92.f - Gus->GetActorLocation().Z) < 300.f
		&& FVector::Dist2D(J->GetActorLocation(), Gus->GetActorLocation()) < 2600.f;
}

void ANSScene::Tick(float Dt)
{
	Super::Tick(Dt);
	StepT += Dt;
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	auto Everyone = [&](TFunctionRef<void(ANSSupervisor*)> Fn) {
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (*It != Gus) Fn(*It);
	};
	switch (Step)
	{
	case ENSSceneStep::GusToCow:
		if (!Gus) { Go(ENSSceneStep::Done); break; }
		if (Gus->ScriptDone())
		{
			Gus->Say(TEXT("C'mon, Bessie. Back to bed."), 3.f);
			if (Cow) { Cow->FollowTarget = Gus; }
			// along the aisle to the front of the empty stall
			Gus->ScriptGo({ FVector(Stall.X + 60.f, -250.f, 0), FVector(Stall.X, -290.f, 0) }, 120.f);
			Go(ENSSceneStep::LeadCow);
		}
		break;
	case ENSSceneStep::LeadCow:
		if (Gus->ScriptDone())
		{
			// hop over the trough into the stall and wave her in (straight over it: the pens' rails are off the navmesh)
			Gus->ScriptGo({ FVector(Stall.X, Stall.Y + 40.f, 0) }, 100.f, true);
			Go(ENSSceneStep::IntoStall);
		}
		break;
	case ENSSceneStep::IntoStall:
		if (Gus->ScriptDone())
		{
			Gus->Hold(60.f, Cow ? Cow->GetActorLocation() : Stall + FVector(0, 300, 0));
			Gus->Say(TEXT("In ya go. Easy... easy..."), 4.f);
			Go(ENSSceneStep::WaitWatch);
		}
		break;
	case ENSSceneStep::WaitWatch:
		// the claw only comes for him once you're out on the floor to see it
		if (StepT > 2.f && J && Watching(J))
		{
			if (Claw) Claw->GrabTarget(Gus);
			Go(ENSSceneStep::WaitClaw);
		}
		else if (StepT > 1.f && FMath::Fmod(StepT, 7.f) < Dt)
		{
			Gus->Hold(60.f, Cow ? Cow->GetActorLocation() : Stall + FVector(0, 300, 0));
			Gus->Say((Coax++ % 2) ? TEXT("Easy, girl... easy...") : TEXT("C'mon, Bessie. In ya go."), 3.f);
		}
		break;
	case ENSSceneStep::WaitClaw:
		if (StepT > 3.f && FMath::Fmod(StepT, 6.f) < Dt) Gus->Say(TEXT("...hey, who's driving that thing?"), 3.f);
		if (Gus->IsGrabbed())
		{
			if (Cow) { Cow->FollowTarget = nullptr; Cow->SetHome(Cow->GetActorLocation()); }
			if (S) S->Toast(TEXT("GUS?!"), FLinearColor(1.f, .45f, .35f), 4.f);
			if (J) J->Cinematic(Gus, 7.5f);
			Go(ENSSceneStep::Grabbed);
		}
		break;
	case ENSSceneStep::Grabbed:
		if (!IsValid(Gus) || Gus->IsActorBeingDestroyed())
		{
			// ground. Everyone on the floor stops and watches the grinder...
			const FVector G = Grinder ? Grinder->Mouth() : FVector(3250, -750, 600);
			Everyone([&](ANSSupervisor* P) { P->Hold(3.6f + FMath::FRand() * 0.6f, G); });
			if (J) J->Cinematic(Grinder, 3.5f);
			Gus = nullptr;
			Go(ENSSceneStep::Watch);
		}
		break;
	case ENSSceneStep::Watch:
		if (StepT > 4.2f)
		{
			// ...and carries on as if nothing happened
			if (Boss) Boss->Say(TEXT("Hm. Line's running a little behind."), 3.f);
			if (Cow) Cow->SetHome(Stall + FVector(0, 300, 0));
			Go(ENSSceneStep::Resume);
		}
		break;
	case ENSSceneStep::Resume:
		if (StepT > 3.f)
		{
			if (Boss && J)
			{
				Boss->Hold(2.5f, J->GetActorLocation());
				Boss->Say(TEXT("Custodian! Back to work."), 4.f);
			}
			if (S)
			{
				S->Toast(TEXT("Mr. Plimpton: \"Custodian! Back to work.\""), FLinearColor(1.f, .85f, .3f), 5.f);
				S->bGusGone = true;
				if (S->MessCleaned >= S->MessTotal && S->Stage == ENSStage::CleanMess) S->SetStage(ENSStage::Promoted);   // mopped up already: a little later, Ms. Hatch
			}
			Go(ENSSceneStep::Done);
		}
		break;
	default: break;
	}
}
