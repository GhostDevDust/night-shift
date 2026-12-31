#include "NSFloors.h"
#include "NightShift.h"
#include "NSVoice.h"
#include "NSAssets.h"
#include "NSCarry.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "NSQuests.h"
#include "NSStory.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/Light.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

const TCHAR* NSFloors::Name(int32 F)
{
	switch (F)
	{
	case 0: return TEXT("Sub-level B");
	case 2: return TEXT("Level 2");
	default: return TEXT("the plant floor");
	}
}

static ANSCharacter* Janitor(const UObject* Ctx)
{
	return Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(Ctx, 0));
}

/** The janitor's feet (world Z). */
static float FeetZ(const ACharacter* C)
{
	return C ? C->GetActorLocation().Z - C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 0.f;
}

// ============================================================================================ the freight lift
ANSLift::ANSLift()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Car = CreateDefaultSubobject<USceneComponent>(TEXT("Car"));
	Car->SetupAttachment(RootComponent);
	FloorKeys = { TEXT("B"), TEXT("1"), TEXT("2") };
	FloorNames = { TEXT("Containment"), TEXT("Plant floor"), TEXT("Administration") };
	FloorZ = { NSFloors::ZB, NSFloors::Z1, NSFloors::Z2 };
	FloorRear = { false, false, true };
}

ANSLift* ANSLift::Get(const UObject* Ctx)
{
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	if (!W) return nullptr;
	for (TActorIterator<ANSLift> It(W); It; ++It) return *It;
	return nullptr;
}

void ANSLift::Build()
{
	if (bBuilt) return;
	bBuilt = true;
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	UStaticMesh* Cyl = NS::Shape(TEXT("Cylinder"));
	UMaterialInterface* Steel = NS::Flat(this, NS::Hex(TEXT("6C7882")), 0.45f);
	UMaterialInterface* Plate = NS::Flat(this, NS::Hex(TEXT("4A5058")), 0.5f);
	UMaterialInterface* Wood = NS::Flat(this, NS::Hex(TEXT("9A6A3A")), 0.8f);
	UMaterialInterface* Bar = NS::Flat(this, NS::Hex(TEXT("C8CCD4")), 0.35f);
	UMaterialInterface* Ink = NS::Flat(this, NS::Hex(TEXT("2B2B35")), 0.45f);
	UMaterialInterface* Yellow = NS::Flat(this, NS::Hex(TEXT("F2C94C")), 0.5f);
	UMaterialInterface* Cream = NS::Flat(this, NS::Hex(TEXT("F4E6C6")), 0.4f);
	UMaterialInterface* Bulb = NS::Flat(this, FLinearColor(1.f, .85f, .6f), 0.3f, 3.f);
	const float D = CarDepth, W = CarWidth, H = CarHeight;
	int32 N = 0;
	auto Box = [&](USceneComponent* P, FVector At, FVector Cm, UMaterialInterface* M, bool bCollide, UStaticMesh* Mesh = nullptr, FRotator R = FRotator::ZeroRotator) {
		UStaticMeshComponent* C = NS::Part(this, P, *FString::Printf(TEXT("LiftPart%d"), N++), Mesh ? Mesh : Cube, At, R, Cm / 100.f);
		C->SetMaterial(0, M);
		C->SetCanEverAffectNavigation(false);
		if (!bCollide) NoCollide(C);
		return C;
	};

	// ---- the car: a steel box open at both ends, wooden bumper boards, a caged bulb
	CarFloor = Box(Car, FVector(0, 0, -6.f), FVector(D + 16.f, W + 16.f, 12.f), Plate, true);
	Box(Car, FVector(0, 0, H + 5.f), FVector(D + 16.f, W + 16.f, 10.f), Steel, true);
	for (float S : { -1.f, 1.f })
	{
		Box(Car, FVector(0, S * (W * 0.5f + 4.f), H * 0.5f), FVector(D + 16.f, 8.f, H), Steel, true);
		for (float Z : { 45.f, 105.f })
			Box(Car, FVector(0, S * (W * 0.5f - 2.f), Z), FVector(D - 20.f, 4.f, 22.f), Wood, false);
	}
	// the corner posts the gates fold against
	for (float Sx : { -1.f, 1.f }) for (float Sy : { -1.f, 1.f })
		Box(Car, FVector(Sx * (D * 0.5f + 2.f), Sy * (W * 0.5f + 2.f), H * 0.5f), FVector(10.f, 10.f, H), Steel, false);
	Box(Car, FVector(0, 0, H - 4.f), FVector(28.f, 28.f, 6.f), Ink, false);
	Box(Car, FVector(0, 0, H - 14.f), FVector(16.f, 16.f, 16.f), Bulb, false, NS::Shape(TEXT("Sphere")));
	CarLamp = NewObject<UPointLightComponent>(this, TEXT("CarLamp"));
	CarLamp->SetupAttachment(Car);
	CarLamp->RegisterComponent();
	CarLamp->SetRelativeLocation(FVector(0, 0, H - 40.f));
	CarLamp->SetIntensityUnits(ELightUnits::Candelas);
	CarLamp->SetIntensity(22.f);
	CarLamp->SetAttenuationRadius(430.f);
	CarLamp->SetLightColor(FLinearColor(1.f, .84f, .62f));
	CarLamp->SetCastShadows(false);
	CarLamp->SetSourceRadius(6.f);

	// ---- the scissor gates: instances (bars + lattice), re-posed while they fold
	for (int32 G = 0; G < 2; ++G)
	{
		UInstancedStaticMeshComponent* I = NewObject<UInstancedStaticMeshComponent>(this, G == 0 ? TEXT("GateFront") : TEXT("GateRear"));
		I->SetupAttachment(Car);
		I->RegisterComponent();
		I->SetStaticMesh(Cube);
		I->SetMaterial(0, Bar);
		I->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		I->SetCanEverAffectNavigation(false);
		I->SetRelativeLocation(FVector((G == 0 ? 1.f : -1.f) * (D * 0.5f + 6.f), 0, 0));
		(G == 0 ? GateFront : GateRear) = I;
		// stops bodies, not eyes: you see (and photograph) through a gate
		UStaticMeshComponent* B = Box(Car, FVector((G == 0 ? 1.f : -1.f) * (D * 0.5f + 6.f), 0, H * 0.5f), FVector(6.f, W, H), Bar, true);
		B->SetHiddenInGame(true);
		B->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		B->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		GateBlock.Add(B);
	}

	// ---- the panel: on the right-hand wall by the front, three floor buttons (2 at the top) and the key switch
	const float PX = D * 0.5f - 62.f, PY = W * 0.5f - 1.f;
	// (above the wooden bumper boards, which run at 94..116)
	Box(Car, FVector(PX, PY - 1.5f, 160.f), FVector(26.f, 3.f, 92.f), Ink, false);
	Box(Car, FVector(PX, PY - 3.4f, 198.f), FVector(10.f, 3.f, 10.f), Cream, false, Cyl, FRotator(0, 0, 90.f));
	Box(Car, FVector(PX, PY - 6.f, 198.f), FVector(2.f, 4.f, 7.f), NS::Flat(this, NS::Hex(TEXT("C99A3E")), 0.3f), false);
	const int32 NF = FloorZ.Num();
	for (int32 F = 0; F < NF; ++F)
	{
		const float Z = 132.f + F * 24.f;
		UStaticMeshComponent* Btn = Box(Car, FVector(PX, PY - 4.f, Z), FVector(14.f, 14.f, 5.f), Cream, false, Cyl, FRotator(0, 0, 90.f));
		// (the crosshair has to land on them: they answer visibility traces, nothing else)
		Btn->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Btn->SetCollisionResponseToAllChannels(ECR_Ignore);
		Btn->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		CarButtons.Add(Btn);
		UStaticMeshComponent* Cap = Box(Car, FVector(PX, PY - 6.8f, Z), FVector(9.f, 9.f, 1.f), NS::Flat(this, FLinearColor(1.f, .55f, .15f), 0.3f, 0.f), false, Cyl, FRotator(0, 0, 90.f));
		ButtonLights.Add(Cap);
		UTextRenderComponent* L = NewObject<UTextRenderComponent>(this, *FString::Printf(TEXT("CarLabel%d"), F));
		L->SetupAttachment(Car);
		L->RegisterComponent();
		L->SetText(FText::FromString(FloorKeys.IsValidIndex(F) ? FloorKeys[F] : FString()));
		L->SetHorizontalAlignment(EHTA_Center);
		L->SetVerticalAlignment(EVRTA_TextCenter);
		L->SetWorldSize(9.f);
		L->SetTextRenderColor(FColor(245, 235, 210));
		// (text faces its +X: turned to face into the car, to the right of its button as you look at it)
		L->SetRelativeLocationAndRotation(FVector(PX - 14.f, PY - 3.5f, Z), FRotator(0, -90.f, 0));
	}
	// the floor directory beside it (T_LiftDirectory, Tools/make_floor_art.py)
	if (UMaterialInterface* Dir = NS::Mat(TEXT("MI_LiftDirectory")))
	{
		UStaticMeshComponent* P = Box(Car, FVector(PX - 62.f, PY - 0.6f, 150.f), FVector(50.f, 60.f, 100.f), Dir, false, NS::Shape(TEXT("Plane")),
			FRotationMatrix::MakeFromZX(FVector(0, -1, 0), FVector(-1, 0, 0)).Rotator());
		P->SetCastShadow(false);
	}

	// ---- the landings: bi-parting doors (top half up into the wall, bottom half down into the floor), a lit letter
	// over each, and a call button beside each
	for (int32 F = 0; F < NF; ++F)
	{
		const float Sg = Side(F) == 0 ? 1.f : -1.f;
		const float Z = LocalFloorZ(F);
		UStaticMeshComponent* Top = Box(RootComponent, FVector(Sg * LandingX, 0, Z + DoorHeight * 0.75f), FVector(10.f, DoorWidth, DoorHeight * 0.5f), Yellow, true);
		UStaticMeshComponent* Bot = Box(RootComponent, FVector(Sg * LandingX, 0, Z + DoorHeight * 0.25f), FVector(10.f, DoorWidth, DoorHeight * 0.5f), Yellow, true);
		// black hazard bands where the halves meet (children of the scaled cubes: in their unit space)
		Box(Top, FVector(0, 0, -42.f), FVector(104.f, 100.f, 16.f), Ink, false);
		Box(Bot, FVector(0, 0, 42.f), FVector(104.f, 100.f, 16.f), Ink, false);
		LandTop.Add(Top);
		LandBottom.Add(Bot);
		// over the door: a dark plate with the lit letter of wherever the car is
		Box(RootComponent, FVector(Sg * (LandingX + 18.f), 0, Z + DoorHeight + 38.f), FVector(4.f, 56.f, 34.f), Ink, false);
		UTextRenderComponent* Ind = NewObject<UTextRenderComponent>(this, *FString::Printf(TEXT("Indicator%d"), F));
		Ind->SetupAttachment(RootComponent);
		Ind->RegisterComponent();
		Ind->SetHorizontalAlignment(EHTA_Center);
		Ind->SetVerticalAlignment(EVRTA_TextCenter);
		Ind->SetWorldSize(24.f);
		Ind->SetTextRenderColor(FColor(255, 170, 60));
		Ind->SetRelativeLocationAndRotation(FVector(Sg * (LandingX + 20.5f), 0, Z + DoorHeight + 38.f), FRotator(0, Sg > 0.f ? 0.f : 180.f, 0));
		Indicators.Add(Ind);
		// the call button: a plate on the landing wall beside the door, the button facing out
		const FVector CallAt(Sg * (LandingX + 18.f), CallY, Z + 118.f);
		Box(RootComponent, CallAt, FVector(4.f, 16.f, 26.f), Ink, false);
		UStaticMeshComponent* Call = Box(RootComponent, CallAt + FVector(Sg * 3.f, 0, -2.f), FVector(13.f, 13.f, 4.f), Cream, false, Cyl, FRotator(Sg > 0.f ? -90.f : 90.f, 0, 0));
		Call->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Call->SetCollisionResponseToAllChannels(ECR_Ignore);
		Call->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		CallButtons.Add(Call);
		ButtonLights.Add(Box(RootComponent, CallAt + FVector(Sg * 5.5f, 0, -2.f), FVector(8.f, 8.f, 1.f), NS::Flat(this, FLinearColor(1.f, .55f, .15f), 0.3f, 0.f), false, Cyl, FRotator(Sg > 0.f ? -90.f : 90.f, 0, 0)));
		UTextRenderComponent* CL = NewObject<UTextRenderComponent>(this, *FString::Printf(TEXT("CallLabel%d"), F));
		CL->SetupAttachment(RootComponent);
		CL->RegisterComponent();
		CL->SetText(FText::FromString(TEXT("CALL")));
		CL->SetHorizontalAlignment(EHTA_Center);
		CL->SetVerticalAlignment(EVRTA_TextCenter);
		CL->SetWorldSize(5.f);
		CL->SetTextRenderColor(FColor(245, 235, 210));
		CL->SetRelativeLocationAndRotation(CallAt + FVector(Sg * 2.5f, 0, 9.f), FRotator(0, Sg > 0.f ? 0.f : 180.f, 0));
	}

	// the motor, riding on the car
	Motor = NewObject<UAudioComponent>(this, TEXT("Motor"));
	Motor->SetupAttachment(Car);
	Motor->RegisterComponent();
	Motor->bAutoActivate = false;
	Motor->SetSound(NS::Sound(TEXT("S_LiftMotor")));
	Motor->AttenuationSettings = NS::Attenuation(2600.f);
	Motor->bAllowSpatialization = true;
	Motor->SetRelativeLocation(FVector(0, 0, H + 40.f));
}

void ANSLift::BeginPlay()
{
	Super::BeginPlay();
	Build();
	Floor = FMath::Clamp(StartFloor, 0, FMath::Max(0, FloorZ.Num() - 1));
	CarZ = LocalFloorZ(Floor);
	Car->SetRelativeLocation(FVector(0, 0, CarZ));
	LandOpen.Init(0.f, FloorZ.Num());
	if (LandOpen.IsValidIndex(Floor)) LandOpen[Floor] = 1.f;
	GateOpen[0] = Side(Floor) == 0 ? 1.f : 0.f;
	GateOpen[1] = Side(Floor) == 1 ? 1.f : 0.f;
	State = EState::Open;
	for (int32 F = 0; F < FloorZ.Num(); ++F) PoseLanding(F, LandOpen[F]);
	PoseGate(0, GateOpen[0]);
	PoseGate(1, GateOpen[1]);
}

void ANSLift::PoseGate(int32 G, float Open)
{
	UInstancedStaticMeshComponent* I = GateMesh(G);
	if (!I || FMath::Abs(GatePosed[G] - Open) < 0.0005f) return;
	GatePosed[G] = Open;
	I->ClearInstances();
	// a folding lattice: 12 uprights that bunch up against the +Y post as it opens, X braces between them in three
	// tiers, rails top and bottom
	const int32 NB = 12;
	const float W = CarWidth, H = CarHeight - 6.f;
	const float S0 = W / (NB - 1), S1 = 4.5f;
	const float S = FMath::Lerp(S0, S1, NS::Smooth(Open));
	auto Y = [&](int32 i) { return W * 0.5f - (NB - 1 - i) * S; };
	auto Add = [&](FVector At, FVector Cm, FRotator R = FRotator::ZeroRotator) { I->AddInstance(FTransform(R, At, Cm / 100.f), false); };
	for (int32 i = 0; i < NB; ++i) Add(FVector(0, Y(i), H * 0.5f + 3.f), FVector(2.6f, 2.6f, H));
	const float Span = Y(NB - 1) - Y(0);
	Add(FVector(0, (Y(0) + Y(NB - 1)) * 0.5f, 6.f), FVector(3.f, Span + 3.f, 3.f));
	Add(FVector(0, (Y(0) + Y(NB - 1)) * 0.5f, H), FVector(3.f, Span + 3.f, 3.f));
	const float Hx = 62.f;
	for (int32 k = 0; k < 3; ++k)
	{
		const float Zc = 40.f + Hx * 0.5f + k * (H - 80.f - Hx) * 0.5f;
		const float Len = FMath::Sqrt(S * S + Hx * Hx);
		const float A = FMath::RadiansToDegrees(FMath::Atan2(Hx, FMath::Max(S, 0.01f)));
		for (int32 i = 0; i < NB - 1; ++i)
		{
			const FVector C(0, (Y(i) + Y(i + 1)) * 0.5f, Zc);
			Add(C, FVector(1.6f, Len, 1.6f), FRotator(0, 0, A));
			Add(C, FVector(1.6f, Len, 1.6f), FRotator(0, 0, -A));
		}
	}
	I->MarkRenderStateDirty();
	if (GateBlock.IsValidIndex(G)) GateBlock[G]->SetCollisionEnabled(Open < 0.25f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
}

void ANSLift::PoseLanding(int32 F, float Open)
{
	if (!LandTop.IsValidIndex(F) || !LandBottom.IsValidIndex(F)) return;
	const float Sg = Side(F) == 0 ? 1.f : -1.f;
	const float Z = LocalFloorZ(F);
	const float K = NS::Smooth(Open) * (DoorHeight * 0.5f + 4.f);
	LandTop[F]->SetRelativeLocation(FVector(Sg * LandingX, 0, Z + DoorHeight * 0.75f + K));
	LandBottom[F]->SetRelativeLocation(FVector(Sg * LandingX, 0, Z + DoorHeight * 0.25f - K));
}

int32 ANSLift::FloorIndex(const FString& Key) const
{
	for (int32 i = 0; i < FloorKeys.Num(); ++i) if (FloorKeys[i].Equals(Key, ESearchCase::IgnoreCase)) return i;
	return INDEX_NONE;
}

FVector ANSLift::CarCentre() const
{
	return GetActorTransform().TransformPosition(FVector(0, 0, CarZ));
}

FVector ANSLift::LandingPoint(int32 F, float Out) const
{
	const float Sg = Side(F) == 0 ? 1.f : -1.f;
	return GetActorTransform().TransformPosition(FVector(Sg * (LandingX + Out), 0, LocalFloorZ(F)));
}

bool ANSLift::IsInside(const AActor* A) const
{
	if (!A) return false;
	const float Feet = A->IsA<ACharacter>() ? FeetZ(Cast<ACharacter>(A)) : A->GetActorLocation().Z;
	const FVector L = GetActorTransform().InverseTransformPositionNoScale(FVector(A->GetActorLocation().X, A->GetActorLocation().Y, Feet));
	return FMath::Abs(L.X) < CarDepth * 0.5f + 4.f && FMath::Abs(L.Y) < CarWidth * 0.5f + 4.f && L.Z > CarZ - 40.f && L.Z < CarZ + CarHeight;
}

bool ANSLift::DoorwayBlocked() const
{
	const int32 F = Floor;
	const float Sg = Side(F) == 0 ? 1.f : -1.f;
	auto In = [&](const AActor* A) {
		if (!A) return false;
		const float Feet = A->IsA<ACharacter>() ? FeetZ(Cast<ACharacter>(A)) : A->GetActorLocation().Z;
		const FVector L = GetActorTransform().InverseTransformPositionNoScale(FVector(A->GetActorLocation().X, A->GetActorLocation().Y, Feet));
		const float X = L.X * Sg;
		return X > CarDepth * 0.5f - 18.f && X < LandingX + 30.f && FMath::Abs(L.Y) < DoorWidth * 0.5f + 20.f && FMath::Abs(L.Z - LocalFloorZ(F)) < 120.f;
	};
	if (In(UGameplayStatics::GetPlayerPawn(this, 0))) return true;
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (In(*It)) return true;
	return false;
}

void ANSLift::AddRider(ANSSupervisor* P) { if (P) Riders.AddUnique(P); }
void ANSLift::RemoveRider(ANSSupervisor* P) { Riders.Remove(P); }

bool ANSLift::HasKey(const ANSCharacter* By) const
{
	if (NeedItem.IsNone()) return true;
	const UNSStory* S = UNSStory::Get(this);
	return S && S->Items.FindRef(NeedItem) > 0;
}

void ANSLift::Request(int32 F)
{
	if (!FloorZ.IsValidIndex(F)) return;
	if (State == EState::Moving) return;            // (it goes where it was sent first)
	if (F == Floor)
	{
		if (State == EState::Closing) { State = EState::Opening; StateT = 0.f; Target = -1; }
		return;
	}
	Target = F;
	State = EState::Closing;
	StateT = 0.f;
	NS::Play(this, TEXT("S_LiftGate"), CarCentre() + FVector(0, 0, 120.f), 0.7f, 1.f, 1800.f);
}

void ANSLift::Snap(int32 F)
{
	if (!FloorZ.IsValidIndex(F)) return;
	Floor = F;
	Target = -1;
	CarZ = LocalFloorZ(F);
	Car->SetRelativeLocation(FVector(0, 0, CarZ));
	for (int32 i = 0; i < LandOpen.Num(); ++i) { LandOpen[i] = i == F ? 1.f : 0.f; PoseLanding(i, LandOpen[i]); }
	GateOpen[0] = Side(F) == 0 ? 1.f : 0.f;
	GateOpen[1] = Side(F) == 1 ? 1.f : 0.f;
	PoseGate(0, GateOpen[0]);
	PoseGate(1, GateOpen[1]);
	State = EState::Open;
	if (Motor) Motor->Stop();
}

int32 ANSLift::ButtonFloor(const UPrimitiveComponent* C, bool& bCall) const
{
	bCall = false;
	if (!C) return INDEX_NONE;
	for (int32 i = 0; i < CarButtons.Num(); ++i) if (CarButtons[i] == C) return i;
	for (int32 i = 0; i < CallButtons.Num(); ++i) if (CallButtons[i] == C) { bCall = true; return i; }
	return INDEX_NONE;
}

bool ANSLift::CanInteract(ANSCharacter* By) const
{
	bool bCall;
	return By && ButtonFloor(By->FocusComp, bCall) != INDEX_NONE;
}

FText ANSLift::GetPrompt(ANSCharacter* By) const
{
	bool bCall;
	const int32 F = ButtonFloor(By ? By->FocusComp : nullptr, bCall);
	if (F == INDEX_NONE) return FText::GetEmpty();
	if (!HasKey(By)) return FText::FromString(TEXT("Freight lift: the key switch is locked (it needs a key)"));
	const FString Key = FloorKeys.IsValidIndex(F) ? FloorKeys[F] : FString();
	const FString Name = FloorNames.IsValidIndex(F) ? FloorNames[F] : FString();
	if (bCall)
	{
		if (IsOpenAt(F)) return FText::FromString(TEXT("The lift's here"));
		if (Target == F) return FText::FromString(TEXT("It's on its way..."));
		return FText::FromString(FString::Printf(TEXT("Call the lift  (it's on %s)"), FloorKeys.IsValidIndex(Floor) ? *FloorKeys[Floor] : TEXT("?")));
	}
	if (F == Floor && State == EState::Open) return FText::FromString(FString::Printf(TEXT("%s: %s  (you're here)"), *Key, *Name));
	return FText::FromString(FString::Printf(TEXT("%s: %s"), *Key, *Name));
}

void ANSLift::Interact(ANSCharacter* By)
{
	bool bCall;
	const int32 F = ButtonFloor(By ? By->FocusComp : nullptr, bCall);
	if (F == INDEX_NONE) return;
	UNSStory* S = UNSStory::Get(this);
	const FVector At = By->FocusComp->GetComponentLocation();
	if (!HasKey(By))
	{
		if (S) S->Toast(TEXT("Locked. The freight lift runs on a key."), FLinearColor(1, 1, 1), 2.5f);
		NS::Play(this, TEXT("S_Clank"), At, 0.35f, 2.f, 900.f);
		return;
	}
	NS::Play(this, TEXT("S_Click"), At, 0.7f, 1.f, 900.f);
	if (!bKeyTurned) { bKeyTurned = true; NS::Play(this, TEXT("S_Keys"), At, 0.6f, 1.f, 900.f); }
	if (bCall) { if (!IsOpenAt(F)) Request(F); return; }
	if (F == Floor && State == EState::Open)
	{
		if (S) S->Toast(FString::Printf(TEXT("You're already on %s."), NSFloors::Name(F)), FLinearColor(1, 1, 1), 2.f);
		return;
	}
	if (State == EState::Moving)
	{
		if (S) S->Toast(TEXT("It's moving. It'll stop where it's going."), FLinearColor(1, 1, 1), 2.f);
		return;
	}
	Request(F);
}

void ANSLift::KeepPlayerAboard(float OldZ)
{
	ANSCharacter* J = Janitor(this);
	if (!J) return;
	// the character rides the car floor on its own (its movement is based on it); if it ever slips under the floor
	// (a hitch on a slow frame going up), lift it back on
	const float TopNow = GetActorLocation().Z + CarZ;
	const FVector L = GetActorTransform().InverseTransformPositionNoScale(J->GetActorLocation());
	if (FMath::Abs(L.X) < CarDepth * 0.5f && FMath::Abs(L.Y) < CarWidth * 0.5f)
	{
		const float Feet = FeetZ(J);
		if (Feet < TopNow - 3.f && Feet > TopNow - 120.f)
		{
			J->SetActorLocation(J->GetActorLocation() + FVector(0, 0, TopNow + 1.f - Feet), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
}

void ANSLift::Tick(float Dt)
{
	Super::Tick(Dt);
	StateT += Dt;
	const float Rate = Dt / 1.1f;          // gates and doors take about a second
	auto Toward = [&](float& V, float To) { V = To > V ? FMath::Min(To, V + Rate) : FMath::Max(To, V - Rate); };
	switch (State)
	{
	case EState::Open:
		break;
	case EState::Closing:
	{
		if (DoorwayBlocked())
		{
			// someone in the doorway: it won't shut on them
			Toward(GateOpen[Side(Floor)], 1.f);
			if (LandOpen.IsValidIndex(Floor)) Toward(LandOpen[Floor], 1.f);
			ClearT += Dt;
			if (ClearT > 1.2f)
			{
				ClearT = -4.f;
				if (UNSStory* S = UNSStory::Get(this)) S->Toast(TEXT("Stand clear of the gate."), FLinearColor(1, 1, 1), 2.f);
			}
			break;
		}
		ClearT = FMath::Min(ClearT, 0.f) + Dt;
		Toward(GateOpen[0], 0.f);
		Toward(GateOpen[1], 0.f);
		for (float& L : LandOpen) Toward(L, 0.f);
		bool bShut = GateOpen[0] <= 0.f && GateOpen[1] <= 0.f;
		for (float L : LandOpen) bShut &= L <= 0.f;
		if (bShut)
		{
			State = EState::Moving;
			StateT = 0.f;
			Vel = 0.f;
			MotorVol = 0.f;
			if (Motor) { Motor->SetVolumeMultiplier(0.01f); Motor->Play(); }
			NS::Play(this, TEXT("S_LiftThunk"), CarCentre() + FVector(0, 0, 100.f), 0.45f, 1.2f, 1500.f);
		}
		break;
	}
	case EState::Moving:
	{
		const float Goal = LocalFloorZ(Target);
		const float Dist = Goal - CarZ;
		const float Dir = Dist >= 0.f ? 1.f : -1.f;
		// pull away, cruise, and ease in to the floor
		const float Want = Dir * FMath::Min(Speed, FMath::Sqrt(2.f * 170.f * FMath::Abs(Dist)) + 10.f);
		Vel = FMath::FInterpConstantTo(Vel, Want, Dt, 260.f);
		const float OldZ = CarZ;
		float NewZ = CarZ + Vel * Dt;
		const bool bThere = FMath::Abs(Dist) < 0.5f || (Dir > 0.f ? NewZ >= Goal : NewZ <= Goal);
		if (bThere) NewZ = Goal;
		CarZ = NewZ;
		Car->SetRelativeLocation(FVector(0, 0, CarZ));
		KeepPlayerAboard(OldZ);
		for (const TWeakObjectPtr<ANSSupervisor>& R : Riders)
		{
			if (!R.IsValid()) continue;
			FVector P = R->GetActorLocation();
			P.Z = GetActorLocation().Z + CarZ;
			R->SetActorLocation(P);
		}
		MotorVol = FMath::FInterpTo(MotorVol, FMath::Clamp(FMath::Abs(Vel) / Speed, 0.25f, 1.f), Dt, 4.f);
		if (Motor) Motor->SetVolumeMultiplier(FMath::Max(0.01f, 0.6f * MotorVol));
		if (bThere)
		{
			Floor = Target;
			Target = -1;
			State = EState::Opening;
			StateT = 0.f;
			Vel = 0.f;
			if (Motor) Motor->Stop();
			NS::Play(this, TEXT("S_LiftThunk"), CarCentre() + FVector(0, 0, 60.f), 0.7f, 1.f, 2000.f);
			NS::Play(this, TEXT("S_LiftDing"), LandingPoint(Floor, 20.f) + FVector(0, 0, DoorHeight + 30.f), 0.6f, 1.f, 3000.f);
		}
		break;
	}
	case EState::Opening:
	{
		if (StateT < 0.35f) break;     // (the ding, then the doors)
		const int32 G = Side(Floor);
		const float Before = GateOpen[G];
		Toward(GateOpen[G], 1.f);
		if (LandOpen.IsValidIndex(Floor)) Toward(LandOpen[Floor], 1.f);
		if (Before <= 0.f && GateOpen[G] > 0.f) NS::Play(this, TEXT("S_LiftGate"), CarCentre() + FVector(0, 0, 120.f), 0.7f, 1.1f, 1800.f);
		if (GateOpen[G] >= 1.f && (!LandOpen.IsValidIndex(Floor) || LandOpen[Floor] >= 1.f)) { State = EState::Open; StateT = 0.f; }
		break;
	}
	}
	PoseGate(0, GateOpen[0]);
	PoseGate(1, GateOpen[1]);
	for (int32 F = 0; F < LandOpen.Num(); ++F) PoseLanding(F, LandOpen[F]);

	// the lit letters over the doors: where the car is (and which way it's going)
	int32 Near = Floor;
	float Best = FLT_MAX;
	for (int32 F = 0; F < FloorZ.Num(); ++F)
	{
		const float D = FMath::Abs(LocalFloorZ(F) - CarZ);
		if (D < Best) { Best = D; Near = F; }
	}
	const FString Arrow = State == EState::Moving ? (Vel > 0.f ? TEXT(" ^") : TEXT(" v")) : TEXT("");
	const FText Ind = FText::FromString((FloorKeys.IsValidIndex(Near) ? FloorKeys[Near] : FString()) + Arrow);
	for (UTextRenderComponent* T : Indicators) if (T) T->SetText(Ind);
	// the buttons light up for where it's been sent
	const int32 NF = FloorZ.Num();
	for (int32 i = 0; i < ButtonLights.Num(); ++i)
	{
		const int32 F = i % FMath::Max(1, NF);
		const bool bLit = Target == F;
		if (UMaterialInstanceDynamic* M = Cast<UMaterialInstanceDynamic>(ButtonLights[i]->GetMaterial(0)))
			M->SetScalarParameterValue(TEXT("Glow"), bLit ? 4.f : 0.f);
	}
}

// ============================================================================================ the promotion
ANSPromotion::ANSPromotion()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ANSPromotion::Go(EStep S)
{
	Step = S;
	StepT = 0.f;
	const ANSSupervisor* H = Hatch.Get();
	const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
	UE_LOG(LogNightShift, Log, TEXT("promotion: step %d (Hatch at %s, janitor at %s)"), (int32)S,
		H ? *H->GetActorLocation().ToCompactString() : TEXT("-"), J ? *J->GetActorLocation().ToCompactString() : TEXT("-"));
}

ANSSupervisor* ANSPromotion::FindHatch()
{
	if (Hatch.IsValid()) return Hatch.Get();
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		if (It->Body.Equals(Manager, ESearchCase::IgnoreCase) || It->DisplayName.Equals(Manager, ESearchCase::IgnoreCase)) { Hatch = *It; break; }
	}
	return Hatch.Get();
}

void ANSPromotion::BeginPlay()
{
	Super::BeginPlay();
	if (!Lift) Lift = ANSLift::Get(this);
	if (ANSSupervisor* H = FindHatch())
	{
		Home = H->GetActorLocation();
		HomeYaw = H->GetActorRotation().Yaw;
		SavedWaypoints = H->Waypoints;
	}
	// already promoted (a later stage, or back through the tunnels): she's at her desk
	UNSStory* S = UNSStory::Get(this);
	if (S && (S->Items.FindRef(TEXT("KeyRing")) > 0 || S->Stage > ENSStage::Promoted)) { Step = EStep::Done; S->Flags.Add(TEXT("hatch_office")); }
}

void ANSPromotion::Replay()
{
	// the pause menu's "The promotion" when it's already happened: play the scene again (nothing given twice)
	if (Step != EStep::Done && Step != EStep::Idle) return;
	bKeys = false;
	Go(EStep::Summon);
}

void ANSPromotion::Begin()
{
	if (Step == EStep::Done) return;
	if (UNSStory* S = UNSStory::Get(this); S && S->Stage < ENSStage::Promoted) S->SetStage(ENSStage::Promoted);
	Go(EStep::Summon);
}

void ANSPromotion::GiveKeys(bool bToss)
{
	if (bKeys) return;
	bKeys = true;
	ANSSupervisor* H = FindHatch();
	ANSCharacter* J = Janitor(this);
	if (bToss && H && J)
	{
		// "Catch." Gus's key ring goes up in a little arc from her hand to yours
		TossFrom = H->GetActorLocation() + H->GetActorForwardVector() * 35.f + H->GetActorRightVector() * 20.f + FVector(0, 0, H->HeadTop() * 0.6f);
		const FTransform Xf(FRotator::ZeroRotator, TossFrom);
		if (ANSPickup* P = GetWorld()->SpawnActorDeferred<ANSPickup>(ANSPickup::StaticClass(), Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			P->Item = TEXT("KeyRing");
			P->MeshName = TEXT("SM_KeyRing");
			P->MeshScale = FVector(1.6f);
			UGameplayStatics::FinishSpawningActor(P, Xf);
			P->SetActorEnableCollision(false);
			Toss = P;
			TossT = 0.f;
			NS::Play(this, TEXT("S_Keys"), TossFrom, 0.7f, 1.05f, 900.f);
			return;
		}
	}
	UNSStory* S = UNSStory::Get(this);
	if (!S) return;
	if (S->Items.FindRef(TEXT("KeyRing")) <= 0) S->AddItem(TEXT("KeyRing"));
	if (J) NS::Play(this, TEXT("S_Keys"), J->GetActorLocation(), 0.8f, 1.f, 800.f);
}

void ANSPromotion::TickToss(float Dt)
{
	if (TossT < 0.f) return;
	TossT += Dt;
	AActor* K = Toss.Get();
	ANSCharacter* J = Janitor(this);
	const float A = FMath::Clamp(TossT / 0.75f, 0.f, 1.f);
	if (K && J)
	{
		const FVector To = J->Camera->GetComponentLocation() + J->Camera->GetForwardVector() * 30.f + FVector(0, 0, -22.f);
		K->SetActorLocation(FMath::Lerp(TossFrom, To, A) + FVector(0, 0, FMath::Sin(A * PI) * 55.f));
		K->SetActorRotation(FRotator(A * 400.f, A * 720.f, 0));
	}
	if (A >= 1.f)
	{
		TossT = -1.f;
		if (K) K->Destroy();
		UNSStory* S = UNSStory::Get(this);
		if (S && S->Items.FindRef(TEXT("KeyRing")) <= 0) S->AddItem(TEXT("KeyRing"));
		if (J) { NS::Play(this, TEXT("S_Keys"), J->GetActorLocation(), 0.9f, 0.95f, 800.f); J->PlayPickup(); }
	}
}

void ANSPromotion::Finish()
{
	UNSStory* S = UNSStory::Get(this);
	GiveKeys();
	if (S)
	{
		S->GiveOrder(Order);
		if (S->Stage < ENSStage::ArenaJob) S->SetStage(ENSStage::ArenaJob);
	}
	if (ANSSupervisor* H = FindHatch())
	{
		if (Lift) Lift->RemoveRider(H);
		H->ScriptStop();
		H->PlaceAt(Home, HomeYaw);
		FVector P = H->GetActorLocation();
		P.Z = Home.Z;
		H->SetActorLocation(P);
		H->Waypoints = SavedWaypoints;
	}
	if (S) S->Flags.Add(TEXT("hatch_office"));      // (back at her desk: her phone calls are hers again)
	Go(EStep::Done);
}

void ANSPromotion::Tick(float Dt)
{
	Super::Tick(Dt);
	StepT += Dt;
	TickToss(Dt);
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Janitor(this);
	ANSSupervisor* H = FindHatch();
	if (!S || !J || Step == EStep::Done) return;
	if (!H || !Lift)
	{
		// (no Hatch or no lift in this level: just hand the keys over)
		if (S->Stage == ENSStage::Promoted) { S->Toast(TEXT("A note under your closet door: PROMOTED. Keys enclosed. - Facilities"), FLinearColor(1.f, .85f, .3f), 6.f); Finish(); }
		return;
	}
	switch (Step)
	{
	case EStep::Idle:
		if (S->Stage == ENSStage::Promoted) Go(EStep::Wait);
		break;
	case EStep::Wait:
		// "a little later": out on the plant floor, not mid-cutscene
		if (StepT > Delay && NSFloors::Of(J->GetActorLocation().Z) == 1 && !J->InCinematic() && !Lift->IsInside(J)) Go(EStep::Summon);
		break;
	case EStep::Summon:
	{
		// she's upstairs: into the car (out of sight), then down it comes
		const int32 Up = Lift->FloorZ.Num() - 1;
		if (Lift->Floor != Up || Lift->State != ANSLift::EState::Open)
		{
			if (Lift->State == ANSLift::EState::Open) Lift->Request(Up);
			break;
		}
		H->ScriptStop();
		H->SetActorLocation(Lift->CarCentre());          // (feet on the car's floor)
		H->PlaceAt(Lift->CarCentre(), Lift->GetActorRotation().Yaw);
		H->Hold(30.f, Lift->LandingPoint(1, 400.f));
		Lift->AddRider(H);
		Lift->Request(1);
		Go(EStep::RideDown);
		break;
	}
	case EStep::RideDown:
		H->Hold(1.f, Lift->LandingPoint(1, 500.f));      // (standing still, facing the doors, all the way down)
		if (Lift->IsOpenAt(1))
		{
			Lift->RemoveRider(H);
			H->Hold(0.f, FVector::ZeroVector);
			H->ScriptGo({ Lift->LandingPoint(1, 150.f) }, 120.f, true);
			Go(EStep::Exit);
		}
		else if (Lift->State == ANSLift::EState::Open && Lift->IsInside(H)) Lift->Request(1);   // (somebody sent it elsewhere)
		break;
	case EStep::Exit:
		if (H->ScriptDone())
		{
			H->Say(TEXT("Custodian! A word."), 3.f);
			ReplanT = 0.f;
			Go(EStep::Approach);
		}
		break;
	case EStep::Approach:
	{
		const FVector Me = J->GetActorLocation();
		const float D = FVector::Dist2D(H->GetActorLocation(), Me);
		if (D < 240.f && NSFloors::Same(Me.Z, H->GetActorLocation().Z + 90.f))
		{
			H->ScriptStop();
			H->Hold(60.f, Me);
			UNSQuests* Q = UNSQuests::Get(this);
			// (someone else's conversation still going: she waits for it, tapping her foot)
			if (Q && Q->Convos.ContainsByPredicate([](const FNSConvo& X) { return X.State == FNSConvo::EState::Playing; })) break;
			if (Q)
			{
				const int32 C = Q->FindConvo(Convo);
				if (C != INDEX_NONE) Q->StartConvo(C);
			}
			Go(EStep::Talk);
			break;
		}
		ReplanT -= Dt;
		if (ReplanT <= 0.f)
		{
			ReplanT = 0.7f;
			FVector Stand = Me + (H->GetActorLocation() - Me).GetSafeNormal2D() * 160.f;
			Stand.Z = H->GetActorLocation().Z;
			H->ScriptGo({ Stand }, 150.f);
		}
		NagT -= Dt;
		if (D > 1400.f && NagT <= 0.f) { NagT = 9.f; H->Say(TEXT("Custodian! Over here!"), 3.f); }
		break;
	}
	case EStep::Talk:
	{
		UNSQuests* Q = UNSQuests::Get(this);
		const int32 C = Q ? Q->FindConvo(Convo) : INDEX_NONE;
		if (C == INDEX_NONE)
		{
			// (no lines written: just do it)
			H->Say(TEXT("Congratulations, custodian. You've been promoted. These were Gus's."), 5.f);
			Finish();
			H->ScriptGo({ Lift->LandingPoint(1, 150.f) }, 120.f);
			Step = EStep::Leave;
			break;
		}
		const FNSConvo& V = Q->Convos[C];
		H->Hold(2.f, J->GetActorLocation());
		if (V.Line >= KeysAtLine) GiveKeys(true);
		if (V.State == FNSConvo::EState::Done)
		{
			GiveKeys();
			S->GiveOrder(Order);
			if (S->Stage < ENSStage::ArenaJob) S->SetStage(ENSStage::ArenaJob);
			H->ScriptGo({ Lift->LandingPoint(1, 150.f) }, 120.f);
			Go(EStep::Leave);
		}
		else if (V.State == FNSConvo::EState::Waiting && StepT > 1.f)
		{
			// broke off (you walked away): she comes after you and starts again
			H->Say(TEXT("Custodian! I'm TALKING to you."), 3.f);
			ReplanT = 0.f;
			Go(EStep::Approach);
		}
		break;
	}
	case EStep::Leave:
		if (H->ScriptDone())
		{
			if (!Lift->IsOpenAt(1))
			{
				if (Lift->State == ANSLift::EState::Open) Lift->Request(1);
				break;
			}
			H->ScriptGo({ Lift->CarCentre() + Lift->GetActorForwardVector() * 60.f }, 110.f, true);
			Go(EStep::Board);
		}
		break;
	case EStep::Board:
		if (!Lift->IsOpenAt(1) && !Lift->IsInside(H)) { H->ScriptGo({ Lift->LandingPoint(1, 150.f) }, 120.f); Go(EStep::Leave); break; }
		if (H->ScriptDone())
		{
			Lift->AddRider(H);
			H->Hold(40.f, Lift->LandingPoint(1, 500.f));
			Lift->Request(Lift->FloorZ.Num() - 1);
			Go(EStep::RideUp);
		}
		break;
	case EStep::RideUp:
	{
		const int32 Up = Lift->FloorZ.Num() - 1;
		H->Hold(1.f, Lift->LandingPoint(1, 500.f));
		if (Lift->IsOpenAt(Up))
		{
			Lift->RemoveRider(H);
			H->Hold(0.f, FVector::ZeroVector);
			TArray<FVector> Path = { Lift->LandingPoint(Up, 150.f) };
			Path.Append(OfficePath);
			H->ScriptGo(Path, 110.f);
			Go(EStep::ToOffice);
		}
		else if (Lift->State == ANSLift::EState::Open && Lift->IsInside(H))
		{
			// you rode along and stopped it somewhere else: she sends it on up
			if (StepT > 2.f) { H->Say(TEXT("My floor is TWO, custodian."), 3.f); Lift->Request(Up); StepT = 0.f; }
		}
		break;
	}
	case EStep::ToOffice:
		if (H->ScriptDone())
		{
			H->Waypoints = SavedWaypoints;
			if (!OfficeLook.IsNearlyZero()) H->Hold(4.f, OfficeLook);
			S->Flags.Add(TEXT("hatch_office"));
			Go(EStep::Done);
		}
		break;
	default: break;
	}
}

// ============================================================================================ the specimen
static const FVector SpecLegSock[4] = { FVector(100, -55, 110), FVector(100, 55, 110), FVector(-100, -55, 110), FVector(-100, 55, 110) };

ANSSpecimen::ANSSpecimen()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	BodyPivot = CreateDefaultSubobject<USceneComponent>(TEXT("BodyPivot"));
	BodyPivot->SetupAttachment(RootComponent);
	auto Part = [this](USceneComponent* P, const TCHAR* N) { return NS::Part(this, P, N, nullptr, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1.f), true); };
	Body = Part(BodyPivot, TEXT("Body"));
	Head = Part(Body, TEXT("Head"));
	Jaw = Part(Head, TEXT("Jaw"));
	Tail = Part(Body, TEXT("Tail"));
	LegFL = Part(RootComponent, TEXT("LegFL"));
	LegFR = Part(RootComponent, TEXT("LegFR"));
	LegBL = Part(RootComponent, TEXT("LegBL"));
	LegBR = Part(RootComponent, TEXT("LegBR"));
	TagText = CreateDefaultSubobject<UTextRenderComponent>(TEXT("TagText"));
	TagText->SetupAttachment(Head);
	for (UStaticMeshComponent* C : { Head.Get(), Jaw.Get(), Tail.Get(), LegFL.Get(), LegFR.Get(), LegBL.Get(), LegBR.Get() }) NoCollide(C);
	Body->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Body->SetCanEverAffectNavigation(false);
	Tags.Add(TEXT("photo:specimen"));
}

void ANSSpecimen::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Body->SetStaticMesh(NS::Mesh(TEXT("SM_SpecBody")));
	Head->SetStaticMesh(NS::Mesh(TEXT("SM_SpecHead")));
	Head->SetRelativeLocation(FVector(150, 0, 170));
	Jaw->SetStaticMesh(NS::Mesh(TEXT("SM_SpecJaw")));
	Jaw->SetRelativeLocation(FVector(25, 0, -25));
	Tail->SetStaticMesh(NS::Mesh(TEXT("SM_SpecTail")));
	Tail->SetRelativeLocation(FVector(-150, 0, 160));
	UStaticMeshComponent* Legs[4] = { LegFL, LegFR, LegBL, LegBR };
	for (int32 i = 0; i < 4; ++i)
	{
		Legs[i]->SetStaticMesh(NS::Mesh(TEXT("SM_SpecLeg")));
		Legs[i]->SetRelativeLocation(SpecLegSock[i]);
	}
	TagText->SetText(FText::FromString(TEXT("H-7")));
	TagText->SetHorizontalAlignment(EHTA_Center);
	TagText->SetVerticalAlignment(EVRTA_TextCenter);
	TagText->SetWorldSize(6.f);
	TagText->SetTextRenderColor(FColor(40, 34, 30));
	TagText->SetCastShadow(false);
	TagText->SetRelativeLocation(FVector(23.6f, 61.f, -15.f));      // (on the yellow tag in its right ear: SM_SpecHead)
	SetActorScale3D(FVector(Scale));
}

void ANSSpecimen::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	T = FMath::FRand() * 10.f;
	if (PenA.IsNearlyZero()) PenA = GetActorLocation();
	if (PenB.IsNearlyZero()) PenB = GetActorLocation();
}

void ANSSpecimen::GoTo(const FVector& P, float InSpeed)
{
	Mode = EMode::Script;
	Goal = FVector(P.X, P.Y, GetActorLocation().Z);
	WantSpeed = InSpeed;
	bArrived = false;
	ModeT = InSpeed;      // (the scripted speed rides in ModeT)
}

void ANSSpecimen::Roar()
{
	RoarT = 1.3f;
	NS::Play(this, TEXT("S_Roar"), Head->GetComponentLocation(), 1.f, FMath::FRandRange(0.9f, 1.05f), 4500.f);
}

bool ANSSpecimen::Steer(float Dt, float MaxSpeed)
{
	const FVector P = GetActorLocation();
	FVector To = Goal - P;
	To.Z = 0.f;
	const float D = To.Size();
	if (D < 35.f) { WantSpeed = 0.f; return true; }
	const float Want = To.Rotation().Yaw;
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0, Want, 0), Dt, MaxSpeed > 250.f ? 4.5f : 2.4f));
	const float Facing = FVector::DotProduct(GetActorForwardVector(), To / D);
	WantSpeed = MaxSpeed * FMath::Clamp((Facing - 0.1f) / 0.6f, 0.f, 1.f) * FMath::Clamp(D / 90.f, 0.3f, 1.f);
	return false;
}

void ANSSpecimen::PoseLegs(float Swing)
{
	UStaticMeshComponent* Legs[4] = { LegFL, LegFR, LegBL, LegBR };
	const float Amp = 26.f * Swing * (Speed > 280.f ? 1.35f : 1.f);
	for (int32 i = 0; i < 4; ++i)
	{
		const float Side = (i == 0 || i == 3) ? 1.f : -1.f;      // trot: diagonal pairs together
		Legs[i]->SetRelativeRotation(FRotator(FMath::Sin(WalkT) * Amp * Side, 0, 0));
	}
}

void ANSSpecimen::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	ANSCharacter* J = Janitor(this);
	const FVector P = GetActorLocation();
	const bool bSeeJ = J && NSFloors::Same(FeetZ(J), P.Z + 50.f) && FVector::Dist(J->GetActorLocation(), P) < 2200.f;
	JawWant = 0.06f + 0.04f * FMath::Sin(T * 1.6f);
	float LookAtJ = bSeeJ ? 1.f : 0.f;
	switch (Mode)
	{
	case EMode::Pen:
	{
		if (PaceT > 0.f) { PaceT -= Dt; WantSpeed = 0.f; }
		else
		{
			Goal = FVector((bPaceB ? PenB : PenA).X, (bPaceB ? PenB : PenA).Y, P.Z);
			if (Steer(Dt, 95.f)) { bPaceB = !bPaceB; PaceT = FMath::FRandRange(2.f, 5.f); }
		}
		LungeCool -= Dt;
		if (J && bGateShut && LungeCool <= 0.f && bSeeJ && FVector::Dist2D(J->GetActorLocation(), GateOut) < 400.f)
		{
			// too close to the bars: it throws itself at them
			Mode = EMode::Lunge;
			ModeT = 0.f;
			bSlammed = false;
			// (Dec 31) stop where the snout meets the bars, not where the body would: the gate's 150 cm out from GateIn
			// toward GateOut; the head and jaw reach this far in front of the body (plus the lean when it slams)
			const FVector Out = (GateOut - GateIn).GetSafeNormal2D();
			float Reach = 0.f;
			for (const UStaticMeshComponent* C : { Head.Get(), Jaw.Get() })
				if (C) Reach = FMath::Max(Reach, (C->Bounds.Origin - P).Size2D() + C->Bounds.SphereRadius * 0.75f);   // (whichever way it faces now)
			const FVector Bars = GateIn + Out * 150.f;
			const FVector Stop = Bars - Out * (Reach + 30.f);
			Goal = FVector(Stop.X, Stop.Y, P.Z);
			Roar();
		}
		GrowlT -= Dt;
		if (GrowlT <= 0.f)
		{
			GrowlT = FMath::FRandRange(6.f, 12.f);
			NS::Play(this, TEXT("S_Growl"), Head->GetComponentLocation(), 0.55f, FMath::FRandRange(0.85f, 1.1f), 2600.f);
		}
		break;
	}
	case EMode::Lunge:
		ModeT += Dt;
		if (!bSlammed)
		{
			if (Steer(Dt, 520.f) || ModeT > 3.f)
			{
				bSlammed = true;
				ModeT = 0.f;
				Speed = 0.f;
				BodyPitch = -14.f;
				if (OnSlam) OnSlam();
				NS::Play(this, TEXT("S_BarSlam"), GateIn, 1.f, FMath::FRandRange(0.9f, 1.05f), 3500.f);
			}
		}
		else
		{
			JawWant = 0.9f;
			WantSpeed = 0.f;
			if (ModeT > 1.8f) { Mode = EMode::Pen; LungeCool = FMath::FRandRange(5.f, 9.f); PaceT = 1.2f; }
		}
		break;
	case EMode::Script:
		if (!bArrived && Steer(Dt, ModeT)) bArrived = true;
		if (bArrived) WantSpeed = 0.f;
		LookAtJ *= 0.6f;
		break;
	case EMode::Maul:
		ModeT -= Dt;
		WantSpeed = 0.f;
		JawWant = 0.75f;
		LookAtJ = 0.f;
		if (ModeT <= 0.f) { Mode = EMode::Script; bArrived = true; ModeT = 0.f; }
		break;
	case EMode::Sniff:
		ModeT -= Dt;
		WantSpeed = 0.f;
		JawWant = 0.12f;
		LookAtJ = 0.f;
		if (FMath::Fmod(T, 1.3f) < Dt) NS::Play(this, TEXT("S_Sniff"), Head->GetComponentLocation(), 0.6f, FMath::FRandRange(0.9f, 1.1f), 2200.f);
		if (ModeT <= 0.f) { Mode = EMode::Script; bArrived = true; ModeT = 0.f; }
		break;
	case EMode::Charge:
		if (AActor* V = Prey.Get())
		{
			Goal = FVector(V->GetActorLocation().X, V->GetActorLocation().Y, P.Z);
			Steer(Dt, 470.f);
			WantSpeed = FMath::Max(WantSpeed, 200.f);
		}
		JawWant = 0.8f;
		break;
	default: break;
	}

	// speed, then the body follows
	Speed = FMath::FInterpTo(Speed, WantSpeed, Dt, WantSpeed > Speed ? 2.6f : 5.f);
	if (Speed > 1.f) SetActorLocation(GetActorLocation() + GetActorForwardVector() * Speed * Dt);
	WalkAmt = FMath::FInterpTo(WalkAmt, FMath::Clamp(Speed / 110.f, 0.f, 1.f), Dt, 6.f);
	WalkT += Dt * (2.2f + Speed / 45.f) * (WalkAmt > 0.02f ? 1.f : 0.f);
	PoseLegs(WalkAmt);

	// head: watching you (or whatever it's told to), sniffing, mauling
	float WantYaw = 0.f, WantPitch = 0.f;
	if (LookT > 0.f) { LookT -= Dt; }
	const FVector LookP = LookT > 0.f ? LookPoint : (LookAtJ > 0.f && J ? J->GetActorLocation() : FVector::ZeroVector);
	if (!LookP.IsNearlyZero())
	{
		const FVector HeadAt = Head->GetComponentLocation();
		const float Rel = FRotator::NormalizeAxis((LookP - HeadAt).Rotation().Yaw - GetActorRotation().Yaw);
		WantYaw = FMath::Clamp(Rel, -55.f, 55.f) * FMath::Max(LookAtJ, LookT > 0.f ? 1.f : 0.f);
		WantPitch = FMath::Clamp((LookP - HeadAt).Rotation().Pitch, -25.f, 20.f) * 0.8f;
	}
	if (Mode == EMode::Maul) { WantYaw = FMath::Sin(T * 17.f) * 28.f; WantPitch = -18.f + FMath::Sin(T * 23.f) * 6.f; }
	if (Mode == EMode::Sniff) { WantYaw = FMath::Sin(T * 2.2f) * 12.f; WantPitch = -32.f + FMath::Sin(T * 13.f) * 4.f; }
	HeadYaw = FMath::FInterpTo(HeadYaw, WantYaw, Dt, Mode == EMode::Maul ? 14.f : 3.f);
	HeadPitch = FMath::FInterpTo(HeadPitch, WantPitch, Dt, 4.f);
	if (RoarT > 0.f) { RoarT -= Dt; JawWant = 1.f; HeadPitch = FMath::FInterpTo(HeadPitch, 12.f, Dt, 6.f); }
	JawOpen = FMath::FInterpTo(JawOpen, JawWant, Dt, 10.f);
	Head->SetRelativeRotation(FRotator(HeadPitch, HeadYaw, FMath::Sin(T * 1.1f) * 3.f));
	Jaw->SetRelativeRotation(FRotator(-JawOpen * 32.f, 0, 0));
	const float Agitated = (Mode == EMode::Lunge || Mode == EMode::Charge || RoarT > 0.f) ? 1.f : 0.f;
	Tail->SetRelativeRotation(FRotator(FMath::Sin(T * 1.3f) * 6.f + Agitated * 10.f, FMath::Sin(T * (1.4f + Agitated * 4.f)) * (18.f + Agitated * 14.f), 0));
	// breathing, a bob in the stride, leaning into a run
	const float Breath = FMath::Sin(T * 1.6f);
	BodyPitch = FMath::FInterpTo(BodyPitch, Speed > 250.f ? -6.f : 0.f, Dt, 3.f);
	BodyPivot->SetRelativeScale3D(FVector(1.f, 1.f + Breath * 0.01f, 1.f + Breath * 0.016f));
	BodyPivot->SetRelativeLocation(FVector(0, 0, FMath::Abs(FMath::Sin(WalkT)) * 5.f * WalkAmt));
	BodyPivot->SetRelativeRotation(FRotator(BodyPitch, 0, FMath::Sin(WalkT) * 2.f * WalkAmt));
}

// ============================================================================================ the arena
ANSArena::ANSArena()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	GateRoot = CreateDefaultSubobject<USceneComponent>(TEXT("GateRoot"));
	GateRoot->SetupAttachment(RootComponent);
	Gate = NS::Part(this, GateRoot, TEXT("Gate"), nullptr, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1.f), true);
	Gate->SetCanEverAffectNavigation(false);
	NoCollide(Gate);
	GateBlock = NS::Part(this, GateRoot, TEXT("GateBlock"), nullptr, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1.f), true);
	GateBlock->SetCanEverAffectNavigation(false);
	Cable = NS::Part(this, RootComponent, TEXT("Cable"), nullptr, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1.f), true);
	NoCollide(Cable);
	Dummy = NS::Part(this, RootComponent, TEXT("Dummy"), nullptr, FVector::ZeroVector, FRotator::ZeroRotator, FVector(1.f), true);
	NoCollide(Dummy);
}

void ANSArena::BeginPlay()
{
	Super::BeginPlay();
	Gate->SetStaticMesh(NS::Mesh(TEXT("SM_PenGate")));
	GateRoot->SetWorldLocationAndRotation(GateAt, FRotator(0, GateYaw, 0));
	GateBlock->SetStaticMesh(NS::Shape(TEXT("Cube")));
	GateBlock->SetRelativeLocation(FVector(0, 0, 160.f));
	GateBlock->SetRelativeScale3D(FVector(0.24f, 4.3f, 3.2f));
	GateBlock->SetHiddenInGame(true);
	GateBlock->SetCollisionProfileName(TEXT("BlockAll"));
	GateBlock->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	GateBlock->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Cable->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
	Cable->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("2B2B35")), 0.4f));
	Cable->SetCastShadow(false);
	Dummy->SetStaticMesh(NS::Mesh(TEXT("SM_ArenaDummy")));
	DummyPos = WinchAt + FVector(0, 0, WinchHeight - 80.f);
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->Tags.Contains(BeaconTag)) continue;
		TArray<ULightComponent*> Ls;
		It->GetComponents<ULightComponent>(Ls);
		for (ULightComponent* L : Ls) { Beacons.Add(L); L->SetVisibility(false); }
	}
	if (Specimen)
	{
		Specimen->OnSlam = [this]() { GateShake = 1.f; };
		Specimen->bGateShut = true;
	}
	// been and gone (back through the tunnels): it's all over down here
	const UNSStory* S = UNSStory::Get(this);
	if (S && S->Flags.Contains(TEXT("trial"))) SetState(EState::After);
	PoseGate();
	PoseDummy();
}

void ANSArena::SetState(EState S)
{
	State = S;
	StateT = 0.f;
	Beat = 0;
	UE_LOG(LogNightShift, Log, TEXT("arena: state %d"), (int32)S);
}

bool ANSArena::InPit(const AActor* A) const
{
	if (!A) return false;
	const FVector D = (A->GetActorLocation() - PitCentre).GetAbs();
	return D.X < PitExtent.X && D.Y < PitExtent.Y && D.Z < PitExtent.Z;
}

void ANSArena::PA(const FString& Line, float Secs, bool bChime)
{
	// only heard down here
	const ANSCharacter* J = Janitor(this);
	if (!J || NSFloors::Of(J->GetActorLocation().Z) != 0) return;
	if (bChime) NS::Play2D(this, TEXT("S_PAChime"), 0.45f);
	// the announcer's voice over the speakers (Dec 31), after the chime
	const FString Voice = NSVoice::VoiceFor(TEXT("PA"));
	const FString Said = Line;
	if (bChime)
	{
		FTimerHandle H;
		GetWorldTimerManager().SetTimer(H, FTimerDelegate::CreateWeakLambda(this, [this, Voice, Said] { NSVoice::Speak(this, Voice, Said, nullptr, 0.8f); }), 0.55f, false);
	}
	else NSVoice::Speak(this, Voice, Said, nullptr, 0.8f);
	const float Len = NSVoice::Length(Voice, Line);
	if (UNSQuests* Q = UNSQuests::Get(this)) Q->Subtitle(TEXT("PA"), Line, Len > 0.f ? FMath::Max(Secs, Len + (bChime ? 1.f : 0.4f)) : Secs);
}

void ANSArena::StartCountdown(float Secs)
{
	// (already counting down: a shorter count wins, e.g. the pause menu's "a trial")
	if (State == EState::Countdown && Secs >= 0.f) { Countdown = FMath::Min(Countdown, Secs); return; }
	if (State != EState::Waiting) return;
	SetState(EState::Countdown);
	if (Secs >= 0.f) Countdown = Secs;
}

void ANSArena::PoseGate()
{
	const float Lift = NS::Smooth(GateOpen) * 300.f;
	const float Shake = GateShake > 0.f ? FMath::Sin(GetWorld()->GetTimeSeconds() * 60.f) * 2.2f * GateShake : 0.f;
	Gate->SetRelativeLocation(FVector(Shake, 0, Lift));
	GateBlock->SetCollisionEnabled(GateOpen < 0.6f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	if (Specimen) Specimen->bGateShut = GateOpen < 0.6f;
}

void ANSArena::PoseDummy()
{
	// the cable runs from the winch down to the hook on the dummy's head
	const float Top = WinchAt.Z + WinchHeight;
	const FVector Hook = bDummyOff ? FVector(WinchAt.X, WinchAt.Y, FMath::Min(Top - 40.f, DummyPos.Z + 400.f)) : DummyPos;
	const float Len = FMath::Max(1.f, Top - Hook.Z);
	Cable->SetWorldLocation(FVector(WinchAt.X, WinchAt.Y, Hook.Z + Len * 0.5f));
	Cable->SetWorldScale3D(FVector(0.025f, 0.025f, Len / 100.f));
	Dummy->SetWorldLocation(DummyPos);
}

void ANSArena::Shred()
{
	if (bDummyOff) return;
	bDummyOff = true;
	DummyVel = FVector(FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(-60.f, 60.f), 40.f);
	NS::Play(this, TEXT("S_Rip"), DummyPos + FVector(0, 0, -100.f), 1.f, 1.f, 3000.f);
	// stuffing everywhere (more mess: no work order wants it yet)
	for (int32 i = 0; i < 3; ++i)
	{
		const FVector2D R = FMath::RandPointInCircle(220.f);
		const FVector At(WinchAt.X + R.X, WinchAt.Y + R.Y, WinchAt.Z);
		ANSPoop* M = GetWorld()->SpawnActorDeferred<ANSPoop>(ANSPoop::StaticClass(), FTransform(FRotator(0, FMath::FRandRange(0.f, 360.f), 0), At),
			nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!M) continue;
		M->Kind = ENSMessKind::Stuffing;
		M->Job = TEXT("extra");
		M->Size = FMath::FRandRange(0.7f, 1.f);
		UGameplayStatics::FinishSpawningActor(M, FTransform(FRotator(0, FMath::FRandRange(0.f, 360.f), 0), At));
	}
}

void ANSArena::HaulOut(ANSCharacter* J)
{
	if (HauledT >= 0.f || !J) return;
	HauledT = 0.f;
	J->bInputLocked = true;
	NS::Play2D(this, TEXT("S_Snarl"), 0.9f);
	UNSCarry::AddHeat(this, 1, UNSStory::Get(this));
}

void ANSArena::TickTrial(float Dt, ANSCharacter* J)
{
	static int32 LoggedBeat = -1;
	if (Beat != LoggedBeat) { LoggedBeat = Beat; UE_LOG(LogNightShift, Log, TEXT("arena: trial beat %d"), Beat); }
	ANSSpecimen* Sp = Specimen;
	const FVector DummyFloor(WinchAt.X, WinchAt.Y, WinchAt.Z);
	// the gate goes up, the dummy comes down
	if (StateT > 0.6f) GateOpen = FMath::Min(1.f, GateOpen + Dt / 2.4f);
	if (!bDummyOff && StateT > 0.3f)
	{
		const FVector Want = DummyFloor + FVector(0, 0, 205.f);
		DummyPos.Z = FMath::FInterpConstantTo(DummyPos.Z, Want.Z, Dt, 330.f);
	}
	if (!Sp) { if (StateT > 6.f) SetState(EState::After); return; }
	const FVector Near = DummyFloor + (GateAt - DummyFloor).GetSafeNormal2D() * 150.f;
	switch (Beat)
	{
	case 0:
		if (GateOpen > 0.55f)
		{
			if (J && InPit(J)) { Sp->Charge(J); PA(TEXT("...is that the CUSTODIAN? Somebody get him OUT of there!"), 4.f, false); Beat = 10; }
			else { Sp->GoTo(Near, 430.f); Beat = 1; }
		}
		break;
	case 10:
		// it's after you: get up the stairs (it doesn't climb), or be hauled out
		if (J && Sp && FVector::Dist2D(Sp->GetActorLocation(), J->GetActorLocation()) < 175.f && InPit(J)) HaulOut(J);
		if (!J || !InPit(J) || HauledT >= 0.f)
		{
			if (J && !InPit(J) && HauledT < 0.f) { Sp->Roar(); Sp->LookAt(J->GetActorLocation()); }
			Sp->GoTo(Near, 430.f);
			Beat = 1;
		}
		break;
	case 1:
		if (Sp->Arrived()) { Sp->LookAt(DummyPos); Sp->Roar(); Sp->Maul(2.8f); NS::Play(this, TEXT("S_Rip"), DummyPos, 0.8f, 1.1f, 3000.f); Beat = 2; }
		break;
	case 2:
		if (Sp->Mode != ANSSpecimen::EMode::Maul) { Shred(); Beat = 3; PaT = 0.f; }
		break;
	case 3:
		PaT += Dt;
		if (PaT > 1.6f) { Sp->GoTo(DrainAt + (DummyFloor - DrainAt).GetSafeNormal2D() * 120.f, 160.f); Beat = 4; }
		break;
	case 4:
		if (Sp->Arrived()) { Sp->LookAt(DrainAt); Sp->Sniff(4.5f); Beat = 5; }
		break;
	case 5:
		if (Sp->Mode != ANSSpecimen::EMode::Sniff)
		{
			Sp->Roar();
			PA(TEXT("Trial fifteen: forty-one seconds. Excellent. And straight to the drain again. It KNOWS what's down there."), 6.f);
			Beat = 6;
			PaT = 0.f;
		}
		break;
	case 6:
		PaT += Dt;
		if (PaT > 6.2f) { PA(TEXT("Return the specimen to holding."), 3.5f); Sp->GoTo(GateAt + FRotator(0, GateYaw, 0).Vector() * 140.f, 150.f); Beat = 7; }
		break;
	case 7:
		if (Sp->Arrived()) { Sp->GoTo(Sp->PenA, 110.f); Beat = 8; }
		break;
	case 8:
		if (Sp->Arrived())
		{
			GateOpen = FMath::Max(0.f, GateOpen - Dt / 2.f);
			if (GateOpen <= 0.f)
			{
				Sp->BackToPen();
				NS::Play(this, TEXT("S_BarSlam"), GateAt, 0.7f, 0.8f, 3000.f);
				SetState(EState::After);
				for (const TWeakObjectPtr<ULightComponent>& L : Beacons) if (L.IsValid()) L->SetVisibility(false);
				if (UNSStory* S = UNSStory::Get(this))
				{
					S->Flags.Add(TEXT("trial"));
					S->SceneText.Empty();
					// (Dec 31: night one keeps it simple, no Underground) Gus's tag on the key ring sends you up to Level 2
					if (S->Stage == ENSStage::ArenaJob) S->SetStage(ENSStage::FindCamera);
				}
				PA(TEXT("Trial over. Thank you, custodian."), 3.f);
			}
		}
		break;
	default: break;
	}
}

void ANSArena::Tick(float Dt)
{
	Super::Tick(Dt);
	StateT += Dt;
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Janitor(this);
	if (!S) return;
	GateShake = FMath::Max(0.f, GateShake - Dt * 2.2f);
	switch (State)
	{
	case EState::Waiting:
		if (S->OrderDone(Order)) SetState(EState::Countdown);
		break;
	case EState::Countdown:
	{
		const float Left = Countdown - StateT;
		if (Beat == 0 && StateT > 1.2f) { PA(TEXT("Arena one: clean. Thank you, custodian."), 3.5f); Beat = 1; }
		if (Beat == 1 && StateT > 5.f) { PA(FString::Printf(TEXT("Trial fifteen begins in %d seconds. Clear the arena."), FMath::RoundToInt(Left)), 4.f); Beat = 2; }
		if (Beat == 2 && Left < 10.f) { PA(TEXT("Ten seconds."), 2.f, false); Beat = 3; }
		const bool bHere = J && NSFloors::Of(J->GetActorLocation().Z) == 0;
		S->SceneText = bHere && StateT > 5.f ? FString::Printf(TEXT("TRIAL IN %d"), FMath::Max(0, FMath::CeilToInt(Left))) : FString();
		S->SceneColor = Left < 10.f ? FLinearColor(1.f, .35f, .3f) : FLinearColor(1.f, .8f, .3f);
		S->SceneObjective = bHere && InPit(J) ? TEXT("Get out of the arena: up the stairs, NOW") : bHere ? TEXT("Trial fifteen: watch from the gallery window") : FString();
		if (Left <= 0.f)
		{
			SetState(EState::Trial);
			NS::Play(this, TEXT("S_Buzzer"), PitCentre + FVector(0, 0, 400.f), 1.f, 1.f, 5000.f);
			for (const TWeakObjectPtr<ULightComponent>& L : Beacons) if (L.IsValid()) L->SetVisibility(true);
			S->SceneText = bHere ? TEXT("TRIAL 15") : FString();
			S->SceneColor = FLinearColor(1.f, .3f, .3f);
		}
		break;
	}
	case EState::Trial:
	{
		TickTrial(Dt, J);
		// (only down here: the chip and the warning don't follow you up the lift)
		const bool bHere = J && NSFloors::Of(J->GetActorLocation().Z) == 0;
		if (State == EState::Trial) S->SceneText = bHere ? TEXT("TRIAL 15") : FString();
		S->SceneObjective = bHere && InPit(J) ? TEXT("RUN! Up the stairs!") : FString();
		break;
	}
	case EState::After:
		if (!S->SceneObjective.IsEmpty() && StateT < 0.5f) S->SceneObjective.Empty();
		break;
	}
	// hauled out by the handlers: a fade, then you're up in the gallery
	if (HauledT >= 0.f)
	{
		const float Was = HauledT;
		HauledT += Dt;
		if (Was < 0.9f && HauledT >= 0.9f && J)
		{
			J->SetActorLocation(Gallery + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
			if (AController* C = J->GetController()) C->SetControlRotation(FRotator(-10.f, GalleryYaw, 0));
			S->Toast(TEXT("Brick hauls you up out of the pit by the collar. \"The PA said CLEAR, custodian.\""), FLinearColor(1.f, .7f, .5f), 6.f);
		}
		S->Blackout = HauledT < 0.9f ? FMath::Clamp((HauledT - 0.2f) / 0.5f, 0.f, 1.f) : FMath::Clamp(1.f - (HauledT - 1.3f) / 0.6f, 0.f, 1.f);
		S->BlackoutText = TEXT("HAULED OUT");
		if (HauledT > 2.f) { HauledT = -1.f; S->Blackout = 0.f; if (J) J->bInputLocked = false; }
	}
	if (State == EState::After && S->SceneText.Len() > 0 && StateT > 1.f) S->SceneText.Empty();
	// the dummy falls once it's torn off the hook
	if (bDummyOff && DummyPos.Z > WinchAt.Z + 18.f)
	{
		DummyVel.Z -= 980.f * Dt;
		DummyPos += DummyVel * Dt;
		if (DummyPos.Z <= WinchAt.Z + 18.f)
		{
			DummyPos.Z = WinchAt.Z + 18.f;
			Dummy->SetWorldRotation(FRotator(0, FMath::FRandRange(0.f, 360.f), 88.f));
			NS::Play(this, TEXT("S_Thunk"), DummyPos, 0.7f, 0.8f, 2500.f);
		}
	}
	PoseGate();
	PoseDummy();
}

// ============================================================================================ things to read
ANSClue::ANSClue()
{
	Reach = 210.f;
	FocusAt = FVector::ZeroVector;
}

FText ANSClue::GetPrompt(ANSCharacter* By) const
{
	const UNSStory* S = UNSStory::Get(this);
	if (bDark && !(S && S->bTorchOn && S->HasKeyRing())) return FText::FromString(TEXT("Too dark to make it out  (F: flashlight)"));
	return FText::FromString(Prompt);
}

void ANSClue::Interact(ANSCharacter* By)
{
	UNSStory* S = UNSStory::Get(this);
	if (!S) return;
	if (bDark && !(S->bTorchOn && S->HasKeyRing()))
	{
		S->Toast(S->HasKeyRing() ? TEXT("Too dark. Your keychain light would help (F).") : TEXT("Too dark to read."), FLinearColor(1, 1, 1), 2.5f);
		return;
	}
	S->Read(this, Title, Body);
	NS::Play2D(this, TEXT("S_Flip"), 0.5f, 1.1f);
	if (UNSQuests* Q = UNSQuests::Get(this)) Q->OnRead(ClueId);
}

// ============================================================================================ security upstairs
ANSPlantWatch::ANSPlantWatch()
{
	Title = TEXT("PLANT SECURITY");
	Contact = FString();
}

void ANSPlantWatch::BeginPlay()
{
	AActor::BeginPlay();         // (not ANSMission's: there's no job to start or carry on)
	for (TActorIterator<ANSZone> It(GetWorld()); It; ++It) Zones.Add(*It);
	Step = ENSMissionStep::GetIn;
	bAimed = true;               // (and the janitor's view is left alone)
	// back with the camera already out of there: nothing to take back
	if (const UNSStory* S = UNSStory::Get(this)) bCameraOut = S->Stage > ENSStage::FindCamera;
}

const TCHAR* ANSPlantWatch::CaughtLine() const
{
	static const TCHAR* Lines[] = { TEXT("HEY! Custodial doesn't come in here!"), TEXT("Gotcha. Staff only, mop boy."), TEXT("Freeze! ...oh, it's the new head janitor. OUT.") };
	return Lines[FMath::RandRange(0, 2)];
}

void ANSPlantWatch::Tick(float Dt)
{
	Super::Tick(Dt);
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Janitor(this);
	if (!S || !J || bCameraOut) return;
	// out of the wing with the camera, unseen: it's yours
	if (S->Items.FindRef(TEXT("BustedPolaroid")) > 0 && !IsTrespassing(J->GetActorLocation()) && !IsCaughtNow())
	{
		OutT += Dt;
		if (OutT > 1.5f)
		{
			bCameraOut = true;
			S->Toast(TEXT("Out of Signal & Imaging with it. Nobody saw a thing."), FLinearColor(.7f, 1.f, .6f), 4.f);
		}
	}
	else OutT = 0.f;
}

void ANSPlantWatch::SendBack()
{
	ANSCharacter* J = Janitor(this);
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
	if (!S) return;
	if (!bCameraOut && S->Items.FindRef(TEXT("BustedPolaroid")) > 0)
	{
		// they take it back: into the reject bin it goes
		S->Items.FindOrAdd(TEXT("BustedPolaroid")) = 0;
		if (S->Stage == ENSStage::CraftCamera) S->Stage = ENSStage::FindCamera;
		if (!CameraHome.IsNearlyZero())
		{
			const FTransform Xf(FRotator(0, 30, 0), CameraHome);
			if (ANSPickup* P = GetWorld()->SpawnActorDeferred<ANSPickup>(ANSPickup::StaticClass(), Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
			{
				P->Item = TEXT("BustedPolaroid");
				P->MeshName = TEXT("SM_PolaroidBusted");
				P->MeshScale = FVector(1.6f);
				UGameplayStatics::FinishSpawningActor(P, Xf);
			}
		}
		S->Toast(TEXT("Kemp takes the camera off you. \"R&D property. It goes back in the bin.\""), FLinearColor(1.f, .5f, .4f), 6.f);
		return;
	}
	S->Toast(WalkedOut, FLinearColor(1.f, .7f, .5f), 6.f);
}
