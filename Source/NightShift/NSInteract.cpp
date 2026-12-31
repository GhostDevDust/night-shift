#include "NSInteract.h"
#include "NSAssets.h"
#include "NSStory.h"
#include "NSCharacter.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Components/SpotLightComponent.h"
#include "NSPlant.h"
#include "EngineUtils.h"
#include "NSCarry.h"

// ------------------------------------------------------------------ pickup
ANSPickup::ANSPickup()
{
	PrimaryActorTick.bCanEverTick = true;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Mesh->SetCanEverAffectNavigation(false);    // small, and they bob, fall and get picked up: not part of the navmesh
}

void ANSPickup::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	if (MeshName != NAME_None)
	{
		Mesh->SetStaticMesh(NS::Mesh(*MeshName.ToString()));
		Mesh->SetRelativeScale3D(MeshScale);
	}
	else
	{
		Mesh->SetStaticMesh(NS::Shape(TEXT("Cube")));
		Mesh->SetRelativeScale3D(ShapeScale);
		Mesh->SetMaterial(0, NS::Flat(this, Color, 0.5f));
	}
}

void ANSPickup::BeginPlay()
{
	Super::BeginPlay();
	OnConstruction(GetActorTransform());
	Base = GetActorLocation();
	T = FMath::FRand() * 6.f;
}

void ANSPickup::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	if (bFall)
	{
		FallVel.Z -= 980.f * Dt;
		const FVector P = GetActorLocation();
		const FVector N = P + FallVel * Dt;
		FHitResult H;
		FCollisionQueryParams Q(TEXT("NSPickupFall"), false, this);
		if (GetWorld()->LineTraceSingleByChannel(H, P, N - FVector(0, 0, 6.f), ECC_Visibility, Q))
		{
			SetActorLocation(H.ImpactPoint + FVector(0, 0, 6.f));
			bFall = false;
			Base = GetActorLocation();
			NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.35f, 1.8f, 1500.f);
		}
		else
		{
			SetActorLocation(N);
			AddActorWorldRotation(FRotator(200.f * Dt, 140.f * Dt, 0));
		}
		return;
	}
	if (bBob)
	{
		SetActorLocation(Base + FVector(0, 0, 4.f + 4.f * FMath::Sin(T * 2.5f)));
		AddActorWorldRotation(FRotator(0, 40.f * Dt, 0));
	}
}

FText ANSPickup::GetPrompt(ANSCharacter*) const
{
	return FText::Format(NSLOCTEXT("NS", "Take", "Take {0}"), UNSStory::ItemName(Item));
}

bool ANSPickup::CanInteract(ANSCharacter*) const
{
	const UNSStory* S = UNSStory::Get(this);
	return !(Item == TEXT("Mop") && S && S->Stage < ENSStage::GrabMop);
}

void ANSPickup::Interact(ANSCharacter* By)
{
	if (UNSStory* S = UNSStory::Get(this)) S->AddItem(Item, Item == FName(TEXT("DuctTape")) ? FMath::Max(Count, 4) : Count); // (four recipes need tape: the roll has four uses)
	if (By) By->PlayPickup();
	if (UNSCarry* C = UNSCarry::Get(this)) C->MarkGone(this);
	Destroy();
}

// ------------------------------------------------------------------ laptop
ANSLaptop::ANSLaptop()
{
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
}

void ANSLaptop::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	Mesh->SetStaticMesh(NS::Mesh(TEXT("SM_Laptop")));
}

FText ANSLaptop::GetPrompt(ANSCharacter*) const
{
	const UNSStory* S = UNSStory::Get(this);
	const int32 U = S ? S->Unread() : 0;
	return U > 0 ? FText::Format(NSLOCTEXT("NS", "LaptopMail", "Use laptop  ({0} new)"), U)
	             : NSLOCTEXT("NS", "Laptop", "Use laptop");
}

void ANSLaptop::Interact(ANSCharacter* By)
{
	if (By) By->OpenLaptop();
}

// ------------------------------------------------------------------ door
ANSDoor::ANSDoor()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(RootComponent);
	Panel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Panel"));
	Panel->SetupAttachment(Hinge);
	Panel->SetCanEverAffectNavigation(false);   // it swings open for people: the navmesh runs through the doorway
	Knob = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Knob"));
	Knob->SetupAttachment(Hinge);
	Knob->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Label = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Label"));
	Label->SetupAttachment(Hinge);
}

void ANSDoor::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	// the door lies in the actor's YZ plane; the hinge is at local Y = -Width/2, it swings toward +X
	Hinge->SetRelativeLocation(FVector(0, -Width * 0.5f, 0));
	Panel->SetStaticMesh(NS::Shape(TEXT("Cube")));
	Panel->SetRelativeLocation(FVector(0, Width * 0.5f, Height * 0.5f));
	Panel->SetRelativeScale3D(FVector(0.07f, Width / 100.f, Height / 100.f));
	Panel->SetMaterial(0, NS::Flat(this, Color, 0.45f));
	Knob->SetStaticMesh(NS::Shape(TEXT("Sphere")));
	Knob->SetRelativeLocation(FVector(7, Width - 14.f, 100));
	Knob->SetRelativeScale3D(FVector(0.09f));
	Knob->SetMaterial(0, NS::Flat(this, FLinearColor(1.f, .8f, .3f), 0.2f));
	Label->SetText(FText::FromString(Sign));
	Label->SetHorizontalAlignment(EHTA_Center);
	Label->SetVerticalAlignment(EVRTA_TextCenter);
	Label->SetWorldSize(13.f);
	Label->SetTextRenderColor(FColor(255, 250, 235));
	Label->SetRelativeLocation(FVector(4.5f, Width * 0.5f, Height * 0.78f));
	Label->SetRelativeRotation(FRotator(0, 0, 0));
}

bool ANSDoor::LockedFor(const ANSCharacter* By, FString* Why) const
{
	FString W;
	bool bLock = false;
	if (bLocked) { bLock = true; W = TEXT("Locked."); }
	else if (bStaffOnly) { bLock = true; W = LockedText.IsEmpty() ? FString(TEXT("Badge access only. (It opens for staff...)")) : LockedText; }
	else if (!NeedItem.IsNone())
	{
		const UNSStory* S = UNSStory::Get(this);
		if (!S || S->Items.FindRef(NeedItem) <= 0) { bLock = true; W = LockedText.IsEmpty() ? FString(TEXT("Locked. It needs a key.")) : LockedText; }
	}
	if (Why) *Why = W;
	return bLock;
}

FText ANSDoor::GetPrompt(ANSCharacter* By) const
{
	FString Why;
	LockedFor(By, &Why);
	return FText::FromString(Why);
}

bool ANSDoor::CanInteract(ANSCharacter* By) const
{
	// (only to say why it won't open: an unlocked door just opens as you walk up)
	return Open < 0.3f && LockedFor(By);
}

void ANSDoor::Interact(ANSCharacter* By)
{
	FString Why;
	if (!LockedFor(By, &Why)) return;
	NS::Play(this, TEXT("S_Clank"), GetActorLocation() + FVector(0, 0, 100.f), 0.4f, 1.7f, 1200.f);
	if (UNSStory* S = UNSStory::Get(this)) S->Toast(Why, FLinearColor(1, 1, 1), 2.5f);
}

void ANSDoor::Tick(float Dt)
{
	Super::Tick(Dt);
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	auto Level = [this](const AActor* A, float Up) { return FMath::Abs(A->GetActorLocation().Z - Up - GetActorLocation().Z) < 200.f; };
	bool bNear = P && !LockedFor(Cast<ANSCharacter>(P)) && Level(P, 92.f) && FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) < 260.f;
	// people open doors too (otherwise they'd walk through them)
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It && !bNear; ++It)
	{
		bNear = !It->IsGrabbed() && Level(*It, 0.f) && FVector::Dist2D(It->GetActorLocation(), GetActorLocation()) < 190.f;
	}
	Open = FMath::FInterpTo(Open, bNear ? 1.f : 0.f, Dt, 6.f);
	Hinge->SetRelativeRotation(FRotator(0, -100.f * NS::Smooth(Open), 0));
}

// ------------------------------------------------------------------ vent
ANSVent::ANSVent()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Hole = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Hole"));
	Hole->SetupAttachment(RootComponent);
	Cover = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cover"));
	Cover->SetupAttachment(RootComponent);
}

void ANSVent::OnConstruction(const FTransform& Tr)
{
	Super::OnConstruction(Tr);
	// a dark duct opening in the wall (the actor's +X points out of the wall), the grille cover on top of it
	Hole->SetStaticMesh(NS::Shape(TEXT("Cube")));
	Hole->SetRelativeLocation(FVector(0.5f, 0, 0));
	Hole->SetRelativeScale3D(FVector(0.02f, 0.56f, 0.36f));
	Hole->SetMaterial(0, NS::Flat(this, FLinearColor(0.02f, 0.02f, 0.025f), 0.9f));
	Hole->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hole->SetCollisionResponseToAllChannels(ECR_Block);
	if (FallT < 0.f)
	{
		Cover->SetStaticMesh(NS::Mesh(TEXT("SM_VentCover")));
		Cover->SetRelativeLocationAndRotation(FVector(1.f, 0, 0), FRotator::ZeroRotator);
	}
	Cover->SetCollisionResponseToAllChannels(ECR_Block);
}

void ANSVent::Unscrew(float Dt)
{
	if (Progress >= 1.f) return;
	Progress = FMath::Min(1.f, Progress + Dt / 2.6f);
	SfxT -= Dt;
	if (SfxT <= 0.f) { SfxT = 0.3f; NS::Play(this, TEXT("S_Scrub"), GetActorLocation(), 0.5f, 2.2f, 1500.f); }
	if (Progress >= 1.f) Open();
}

void ANSVent::OpenQuietly()
{
	// opened on an earlier visit: no cover, nothing left inside
	Progress = 1.f;
	FallT = 100.f;
	Cover->SetVisibility(false);
	Cover->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void ANSVent::Open()
{
	if (UNSCarry* C = UNSCarry::Get(this)) C->MarkGone(this);
	FallT = 0.f;
	CoverVel = GetActorForwardVector() * 120.f + FVector(0, 0, 60.f);
	Cover->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.8f, 0.8f, 2500.f);
	if (UNSStory* S = UNSStory::Get(this)) S->Toast(TEXT("The cover pops off... something's in there."), FLinearColor(.7f, 1.f, .6f), 3.f);
	int32 i = 0;
	for (const FName& Id : Contents)
	{
		FActorSpawnParameters P;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector At = GetActorLocation() + GetActorForwardVector() * 25.f + GetActorRightVector() * (i * 22.f - 10.f);
		const FTransform Xf(FRotator(0, FMath::FRandRange(0.f, 360.f), 0), At);
		ANSPickup* Pk = GetWorld()->SpawnActorDeferred<ANSPickup>(ANSPickup::StaticClass(), Xf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!Pk) continue;
		Pk->Item = Id;
		if (Id == TEXT("Flashlight")) Pk->MeshName = TEXT("SM_Flashlight");
		else if (Id == TEXT("Memo")) Pk->MeshName = TEXT("SM_Memo");
		Pk->MeshScale = FVector(1.4f);
		Pk->bFall = true;
		Pk->FallVel = GetActorForwardVector() * FMath::FRandRange(60.f, 120.f) + FVector(0, 0, 50.f);
		UGameplayStatics::FinishSpawningActor(Pk, Xf);
		++i;
	}
}

void ANSVent::Tick(float Dt)
{
	Super::Tick(Dt);
	if (FallT < 0.f)
	{
		// screws loosening: the cover rattles as you work at it
		const float J = Progress > 0.f && Progress < 1.f ? FMath::Sin(GetWorld()->GetTimeSeconds() * 40.f) * 0.6f * Progress : 0.f;
		Cover->SetRelativeRotation(FRotator(0, 0, J));
		return;
	}
	if (FallT > 3.f) return;
	FallT += Dt;
	CoverVel.Z -= 980.f * Dt;
	FVector P = Cover->GetComponentLocation() + CoverVel * Dt;
	const float Floor = 2.f;
	if (P.Z <= Floor + 2.f)
	{
		P.Z = Floor + 2.f;
		CoverVel = FVector::ZeroVector;
		Cover->SetWorldRotation(FRotator(-90.f, GetActorRotation().Yaw, 0));   // lying flat
		if (FallT < 10.f) { NS::Play(this, TEXT("S_Clank"), P, 0.6f, 1.4f, 2000.f); FallT = 10.f; }
	}
	else
	{
		Cover->AddWorldRotation(FRotator(-260.f * Dt, 0, 90.f * Dt));
	}
	Cover->SetWorldLocation(P);
}

// ------------------------------------------------------------------ tape light
ANSTapeLight::ANSTapeLight()
{
	PrimaryActorTick.bCanEverTick = true;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Mesh->SetCanEverAffectNavigation(false);
	Spot = CreateDefaultSubobject<USpotLightComponent>(TEXT("Spot"));
	Spot->SetupAttachment(Mesh);
	Spot->SetRelativeLocation(FVector(14.f, 0, 0));
	Spot->SetIntensityUnits(ELightUnits::Candelas);
	Spot->SetIntensity(90.f);
	Spot->SetAttenuationRadius(1600.f);
	Spot->SetOuterConeAngle(30.f);
	Spot->SetInnerConeAngle(12.f);
	Spot->SetLightColor(FLinearColor(1.f, .93f, .78f));
	Spot->SetCastShadows(true);
	Spot->SetVolumetricScatteringIntensity(2.f);
}

void ANSTapeLight::BeginPlay()
{
	Super::BeginPlay();
	Mesh->SetStaticMesh(NS::Mesh(TEXT("SM_TapeLight")));
	Mesh->SetRelativeScale3D(FVector(1.2f));
	NS::Play(this, TEXT("S_Scrub"), GetActorLocation(), 0.6f, 0.7f, 1500.f);   // r-r-rip
}

FText ANSTapeLight::GetPrompt(ANSCharacter*) const { return NSLOCTEXT("NS", "TakeTape", "Peel off the Tape Light"); }

void ANSTapeLight::Interact(ANSCharacter* By)
{
	if (UNSStory* S = UNSStory::Get(this))
	{
		S->OwnedTools.Add(ENSTool::TapeLight);
		S->Equip(ENSTool::TapeLight);
		NS::Play2D(this, TEXT("S_Pickup"), 0.6f);
	}
	Destroy();
}

void ANSTapeLight::Tick(float Dt)
{
	Super::Tick(Dt);
	CheckT -= Dt;
	if (CheckT > 0.f) return;
	CheckT = 0.5f;
	const float Now = GetWorld()->GetTimeSeconds();
	// anyone who can see the light comes over to look (once in a while each)
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		ANSSupervisor* P = *It;
		const FVector Eye = P->GetActorLocation() + FVector(0, 0, 160.f);
		const float D = FVector::Dist(Eye, GetActorLocation());
		if (D > 1500.f || D < 120.f) continue;
		if (const float* Last = Seen.Find(P); Last && Now - *Last < 30.f) continue;
		const FVector To = (GetActorLocation() - Eye).GetSafeNormal();
		if (FVector::DotProduct(P->GetActorForwardVector(), To) < -0.2f) continue;     // behind them
		FHitResult H;
		FCollisionQueryParams Q(TEXT("NSTapeLOS"), false, this);
		Q.AddIgnoredActor(P);
		if (GetWorld()->LineTraceSingleByChannel(H, Eye, GetActorLocation(), ECC_Visibility, Q) && H.Distance < D - 40.f) continue;
		if (P->Investigate(GetActorLocation())) Seen.Add(P, Now);
	}
}
