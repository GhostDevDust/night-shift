#include "NSGrate.h"
#include "NSAssets.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "NSPlayerController.h"
#include "NSQuests.h"
#include "NSCarry.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"


ANSGrate::ANSGrate()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Lid = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Lid"));
	Lid->SetupAttachment(RootComponent);
}

void ANSGrate::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Lid->SetStaticMesh(NS::Shape(TEXT("Cube")));
	Lid->SetRelativeLocation(FVector(0, 0, 1.75f));
	Lid->SetRelativeScale3D(FVector(Size / 100.f, Size / 100.f, 0.035f));
	Lid->SetCollisionProfileName(TEXT("BlockAll"));
	Lid->SetHiddenInGame(true);
	Lid->SetCastShadow(false);
}

void ANSGrate::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	Build();
	T = FMath::FRand() * 10.f;
}

void ANSGrate::Build()
{
	if (bBuilt) return;
	bBuilt = true;
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	auto Box = [&](const TCHAR* Name, FVector At, FVector Cm, UMaterialInterface* M, bool bShadow = true) {
		UStaticMeshComponent* C = NS::Part(this, RootComponent, Name, Cube, At, FRotator::ZeroRotator, Cm / 100.f);
		C->SetMaterial(0, M);
		NoCollide(C);
		C->SetCastShadow(bShadow);
		Parts.Add(C);
		return C;
	};
	// the pit: black walls lining the hole in the floor, and still, dark water at the bottom
	UMaterialInterface* Black = NS::Flat(this, FLinearColor(0.006f, 0.007f, 0.007f), 0.9f);
	const float H = 38.5f;                   // the hole is 80 x 80; the floor's skin laps a centimetre over its edge
	const float Zc = -Depth * 0.5f + 0.1f;
	Box(TEXT("PitN"), FVector(H, 0, Zc), FVector(1, H * 2 + 1, Depth + 0.2f), Black, false);
	Box(TEXT("PitS"), FVector(-H, 0, Zc), FVector(1, H * 2 + 1, Depth + 0.2f), Black, false);
	Box(TEXT("PitE"), FVector(0, H, Zc), FVector(H * 2 + 1, 1, Depth + 0.2f), Black, false);
	Box(TEXT("PitW"), FVector(0, -H, Zc), FVector(H * 2 + 1, 1, Depth + 0.2f), Black, false);
	Box(TEXT("Water"), FVector(0, 0, -Depth + 1.f), FVector(H * 2, H * 2, 2), NS::Flat(this, NS::Hex(TEXT("0C1612")), 0.06f), false);

	// the grate: a heavy iron frame, slats one way, one bar across
	UMaterialInterface* Iron = NS::Flat(this, NS::Hex(TEXT("3A3430")), 0.55f);
	// the frame covers the floor round the hole (a 1 m grate fills its floor tile and hides every cut in it)
	const float S = Size, F = FMath::Max(7.f, (Size - 80.f) * 0.5f);
	Box(TEXT("FrameA"), FVector(0, S * 0.5f - F * 0.5f, 1.75f), FVector(S, F, 3.5f), Iron);
	Box(TEXT("FrameB"), FVector(0, -S * 0.5f + F * 0.5f, 1.75f), FVector(S, F, 3.5f), Iron);
	Box(TEXT("FrameC"), FVector(S * 0.5f - F * 0.5f, 0, 1.75f), FVector(F, S, 3.5f), Iron);
	Box(TEXT("FrameD"), FVector(-S * 0.5f + F * 0.5f, 0, 1.75f), FVector(F, S, 3.5f), Iron);
	const float In = S - F * 2.f;
	const int32 N = 6;
	for (int32 k = 1; k <= N; ++k)
	{
		const float Y = -In * 0.5f + In * k / (N + 1);
		Box(*FString::Printf(TEXT("Slat%d"), k), FVector(0, Y, 1.6f), FVector(In + 1.f, 2.4f, 3.f), Iron);
	}
	Box(TEXT("Cross"), FVector(0, 0, 1.1f), FVector(2.4f, In + 1.f, 2.2f), Iron);

	// the eyes: one pair always, a second smaller pair that pokes up now and then
	BuildEyes(Pair[0], FVector(-6.f, 8.f, 0), 1.9f, TEXT("A"));
	BuildEyes(Pair[1], FVector(16.f, -17.f, 0), 1.45f, TEXT("B"));
}

void ANSGrate::BuildEyes(FEyes& E, const FVector& Home, float Sc, const TCHAR* Tag)
{
	E.Home = Home;
	E.Scale = Sc;
	E.NextBlink = FMath::FRandRange(1.5f, 4.f);
	E.Root = NewObject<USceneComponent>(this, *FString::Printf(TEXT("Eyes%s"), Tag));
	E.Root->SetupAttachment(RootComponent);
	E.Root->RegisterComponent();
	UMaterialInterface* White = NS::Flat(this, NS::Hex(TEXT("EFE6C2")), 0.4f, 2.2f);
	UMaterialInterface* Dark = NS::Flat(this, FLinearColor(0.008f, 0.008f, 0.009f), 0.3f);
	UMaterialInterface* LidMat = NS::Flat(this, FLinearColor(0.006f, 0.007f, 0.007f), 0.9f);
	for (int32 i = 0; i < 2; ++i)
	{
		const float Y = (i == 0 ? -3.3f : 3.3f) * Sc;
		auto P = [&](const TCHAR* What, FVector At, FVector Scale, UMaterialInterface* M) {
			UStaticMeshComponent* C = NS::Part(this, E.Root, *FString::Printf(TEXT("Eye%s%s%d"), Tag, What, i), NS::Shape(TEXT("Sphere")), At, FRotator::ZeroRotator, Scale);
			C->SetMaterial(0, M);
			NoCollide(C);
			C->SetCastShadow(false);
			Parts.Add(C);
			return C;
		};
		E.White[i] = P(TEXT("White"), FVector(0, Y, 0), FVector(0.05f, 0.05f, 0.044f) * Sc, White);
		E.Pupil[i] = P(TEXT("Pupil"), FVector(1.9f * Sc, Y, -0.3f * Sc), FVector(0.022f * Sc), Dark);
		E.Lid[i] = P(TEXT("Lid"), FVector(0.45f * Sc, Y, 4.2f * Sc), FVector(0.055f * Sc), LidMat);
	}
	E.Root->SetVisibility(false, true);
}

// --------------------------------------------------------------------------------------------- looking around
int32 ANSGrate::ContactIndex() const
{
	const UNSQuests* Q = UNSQuests::Get(this);
	return Q ? Q->FindContact(Contact) : INDEX_NONE;
}

FVector ANSGrate::ArrivalPoint() const
{
	return GetActorLocation() + FRotator(0, ArriveYaw, 0).Vector() * 140.f + FVector(0, 0, 92.f);
}

FRotator ANSGrate::ArrivalFacing() const
{
	return FRotator(-30.f, ArriveYaw + 180.f, 0);
}

FVector ANSGrate::EyesAt() const
{
	return Pair[0].Root ? Pair[0].Root->GetComponentLocation() : GetActorLocation() - FVector(0, 0, 14.f);
}

bool ANSGrate::Watched() const
{
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		if (It->bHuman || It->IsGrabbed()) continue;
		if (FVector::Dist2D(It->GetActorLocation(), GetActorLocation()) < WatchRange && FMath::Abs(It->GetActorLocation().Z - GetActorLocation().Z) < 250.f) return true;
	}
	return false;
}

bool ANSGrate::NearestToPlayer(const APawn* P) const
{
	if (!P) return false;
	const float Mine = FVector::Dist2D(P->GetActorLocation(), GetActorLocation());
	for (TActorIterator<ANSGrate> It(GetWorld()); It; ++It)
	{
		if (*It != this && FVector::Dist2D(P->GetActorLocation(), It->GetActorLocation()) < Mine) return false;
	}
	return true;
}

void ANSGrate::PoseEyes(FEyes& E, float Dt, const FVector& LookAt, bool bTalkingNow)
{
	if (!E.Root) return;
	const bool bShow = E.Out > 0.02f;
	if (E.Root->IsVisible() != bShow) E.Root->SetVisibility(bShow, true);
	if (!bShow) return;
	// up from the black water to just under the bars, bobbing a little (more when they're the one talking)
	const float Bob = FMath::Sin(T * 1.7f + E.Home.X) * 0.8f + (bTalkingNow ? FMath::Sin(T * 9.f) * 0.5f : 0.f);
	// lurking a little way down; right up under the bars when they're talking to you
	const float Top = bTalking ? -1.5f - 2.4f * E.Scale : -6.f - 4.5f * E.Scale;
	const float Z = FMath::Lerp(-Depth + 14.f, Top, NS::Smooth(E.Out)) + Bob;
	E.Root->SetRelativeLocation(E.Home + FVector(0, 0, Z));
	// face whoever they're watching, level
	const FVector Dir = (LookAt - E.Root->GetComponentLocation()).GetSafeNormal();
	const FRotator R = FMath::Abs(Dir.Z) > 0.97f ? FRotationMatrix::MakeFromX(Dir).Rotator() : FRotationMatrix::MakeFromXZ(Dir, FVector::UpVector).Rotator();
	E.Root->SetWorldRotation(R);
	// blinks, and lids that sit a bit lower when they're wary
	E.NextBlink -= Dt;
	if (E.NextBlink <= 0.f) { E.Blink = 1.f; E.NextBlink = FMath::FRandRange(bTalkingNow ? 1.2f : 2.f, bTalkingNow ? 3.f : 5.5f); }
	E.Blink = FMath::Max(0.f, E.Blink - Dt * 7.f);
	const float Close = FMath::Max(FMath::Sin(E.Blink * PI), E.Squint);
	for (int32 i = 0; i < 2; ++i)
	{
		if (!E.Lid[i]) continue;
		const FVector L = E.Lid[i]->GetRelativeLocation();
		E.Lid[i]->SetRelativeLocation(FVector(L.X, L.Y, FMath::Lerp(4.2f, 0.2f, Close) * E.Scale));
	}
}

void ANSGrate::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	UNSQuests* Q = UNSQuests::Get(this);
	const int32 CI = ContactIndex();
	const bool bReady = Q && Q->ContactReady(CI);
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0);
	const APawn* P = PC ? PC->GetPawn() : nullptr;
	const FVector Cam = PC && PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : GetActorLocation() + FVector(0, 0, 150.f);
	// (only from this floor: the plant's other floors are right over and under the closet's drain)
	const float D = P && FMath::Abs(P->GetActorLocation().Z - 92.f - GetActorLocation().Z) < 300.f ? FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) : 1e9f;
	const bool bWatched = Watched();
	DuckT = FMath::Max(0.f, DuckT - Dt);
	PsstT = FMath::Max(0.f, PsstT - Dt);
	// been here: it's a stop on the tunnels now
	if (!bVisited && P && D < 380.f && !StopId.IsEmpty())
	{
		if (UNSCarry* C = UNSCarry::Get(this))
		{
			C->Visit(StopId, StopName.IsEmpty() ? StopId : StopName, UNSCarry::MapOf(GetWorld()));
			bVisited = true;
		}
	}

	// one of them walked up mid-talk: they're gone
	if (bTalking && bWatched && Q && Q->Contacts.IsValidIndex(CI))
	{
		if (ANSPlayerController* NPC = Talker.Get()) NPC->CloseGrate();
		const FNSContact& K = Q->Contacts[CI];
		Whisper(K.Company.Num() > 0 ? K.Company : TArray<FNSContact::FLine>{ { 0, TEXT("Company. GO.") } });
		Duck(8.f);
	}

	const bool bWant = bReady && (bTalking || (P && NearestToPlayer(P) && D < SeeRange && DuckT <= 0.f && !bWatched));
	Up = FMath::FInterpTo(Up, bWant ? 1.f : 0.f, Dt, bWant ? 2.2f : 5.f);
	if (WasUp > 0.6f && Up <= 0.6f) NS::Play(this, TEXT("S_Bubble"), GetActorLocation() - FVector(0, 0, 60.f), 0.5f, 0.6f, 900.f);
	// the second pair: up while it's in the talk, otherwise a peek now and then
	if (!bTalking && Up > 0.9f)
	{
		PipT -= Dt;
		if (PipT <= 0.f) { PipWant = PipWant > 0.5f ? 0.f : 1.f; PipT = PipWant > 0.5f ? FMath::FRandRange(2.f, 3.5f) : FMath::FRandRange(6.f, 12.f); }
	}
	Pair[0].Out = Up;
	Pair[1].Out = FMath::FInterpTo(Pair[1].Out, Up > 0.5f && PipWant > 0.5f ? 1.f : 0.f, Dt, 3.f);
	Pair[0].Squint = bTalking ? 0.f : FMath::Clamp((450.f - D) / 450.f, 0.f, 0.35f);   // wary of you up close until they know you
	if (Q && Q->Contacts.IsValidIndex(CI) && Q->Contacts[CI].bMet) Pair[0].Squint = 0.f;
	PoseEyes(Pair[0], Dt, Cam, bTalking && Speaker == 0);
	PoseEyes(Pair[1], Dt, Cam, bTalking && Speaker == 1);

	// lines said out in the plant
	if (SayQ.Num() > 0 || SayT > 0.f)
	{
		SayT -= Dt;
		if (SayT <= 0.f && SayQ.Num() > 0)
		{
			const FNSContact::FLine L = SayQ[0];
			SayQ.RemoveAt(0);
			SetSpeaker(L.Who);
			const float Secs = FMath::Clamp(1.2f + L.Say.Len() * 0.055f, 2.f, 5.5f);
			if (Q) Q->Subtitle(Q->SpeakerName(CI, L.Who), L.Say, Secs);
			NS::Play(this, TEXT("S_Psst"), GetActorLocation(), 0.55f, FMath::FRandRange(L.Who == 1 ? 1.15f : 0.85f, L.Who == 1 ? 1.3f : 1.f), 1400.f);
			SayT = Secs;
		}
		else if (SayT <= 0.f && SayQ.Num() == 0)
		{
			SayT = 0.f;
			if (!bTalking) PipWant = 0.f;
			if (bDuckAfter) { Duck(6.f); bDuckAfter = false; }
		}
	}

	if (bReady && P && !bTalking && Up > 0.9f)
	{
		FNSContact& K = Q->Contacts[CI];
		// the first time you actually look at them
		if (!K.bSpotted)
		{
			const FVector To = EyesAt() + FVector(0, 0, 14.f) - Cam;
			const float Dist = To.Size();
			bool bLooking = Dist < 700.f && FVector::DotProduct(To / Dist, PC->PlayerCameraManager->GetCameraRotation().Vector()) > 0.9f;
			if (bLooking)
			{
				FHitResult H;
				FCollisionQueryParams QP(TEXT("NSGrateLOS"), false, P);
				QP.AddIgnoredActor(this);
				bLooking = !GetWorld()->LineTraceSingleByChannel(H, Cam, EyesAt() + FVector(0, 0, 16.f), ECC_Visibility, QP);
			}
			SeenT = bLooking ? SeenT + Dt : 0.f;
			if (SeenT > 0.45f && Q->OnSeen(CI))
			{
				Whisper(K.Spotted, true);
				PipWant = 1.f;
			}
		}
		// later on, a little hello when you come by
		else if (K.bMet && WasUp <= 0.85f && PsstT <= 0.f && SayQ.Num() == 0 && K.Psst.Num() > 0)
		{
			Whisper({ { 0, K.Psst[FMath::RandRange(0, K.Psst.Num() - 1)] } });
			PsstT = 45.f;
		}
	}
	WasUp = Up;
}

// --------------------------------------------------------------------------------------------- talking
void ANSGrate::Whisper(const TArray<FNSContact::FLine>& Lines, bool bThenDuck)
{
	SayQ = Lines;
	SayT = 0.f;
	bDuckAfter = bThenDuck;
}

void ANSGrate::SetSpeaker(int32 Who)
{
	Speaker = Who;
	if (Who == 1) PipWant = 1.f;
}

void ANSGrate::BeginTalk(ANSPlayerController* PC)
{
	bTalking = true;
	Talker = PC;
	SayQ.Reset();
	SayT = 0.f;
	Speaker = 0;
}

void ANSGrate::EndTalk()
{
	bTalking = false;
	Talker.Reset();
	PipWant = 0.f;
	PipT = FMath::FRandRange(6.f, 12.f);
	PsstT = 45.f;
}

FText ANSGrate::GetPrompt(ANSCharacter*) const
{
	const UNSQuests* Q = UNSQuests::Get(this);
	const int32 CI = ContactIndex();
	if (!Q || !Q->Contacts.IsValidIndex(CI) || !Q->Contacts[CI].bMet) return NSLOCTEXT("NS", "GrateHi", "Crouch down and talk to the eyes");
	for (const FNSCard& C : Q->Cards)
	{
		if (C.State == ENSCardState::Pinned && !C.bPassed) return NSLOCTEXT("NS", "GratePass", "Pass something down the grate");
	}
	return NSLOCTEXT("NS", "GrateTalk", "Talk to the Underground");
}

bool ANSGrate::CanInteract(ANSCharacter*) const
{
	return EyesUp() && !bTalking;
}

void ANSGrate::Interact(ANSCharacter* By)
{
	if (ANSPlayerController* PC = By ? Cast<ANSPlayerController>(By->GetController()) : nullptr) PC->OpenGrate(this);
}
