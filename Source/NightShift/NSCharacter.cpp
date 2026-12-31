#include "NSCharacter.h"
#include "NSChase.h"
#include "NSAssets.h"
#include "NSStory.h"
#include "NSInteract.h"
#include "NSPlant.h"
#include "NSPlayerController.h"
#include "NSQuests.h"
#include "NSStealth.h"
#include "NSTail.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Engine/TextureRenderTarget2D.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

ANSCharacter::ANSCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	GetCapsuleComponent()->InitCapsuleSize(34.f, 88.f);
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetCapsuleComponent());
	Camera->SetRelativeLocation(FVector(0, 0, 66.f));
	Camera->bUsePawnControlRotation = true;
	Camera->SetFieldOfView(88.f);

	ViewRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ViewRoot"));
	ViewRoot->SetupAttachment(Camera);
	MopRoot = CreateDefaultSubobject<USceneComponent>(TEXT("MopRoot"));
	MopRoot->SetupAttachment(ViewRoot);
	CamRoot = CreateDefaultSubobject<USceneComponent>(TEXT("CamRoot"));
	CamRoot->SetupAttachment(ViewRoot);
	LightRoot = CreateDefaultSubobject<USceneComponent>(TEXT("LightRoot"));
	LightRoot->SetupAttachment(ViewRoot);
	HeldLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("HeldLight"));
	HeldLight->SetupAttachment(LightRoot);
	HeldLight->SetRelativeLocation(FVector(16.f, 0, 0));
	HeldLight->SetIntensityUnits(ELightUnits::Candelas);
	HeldLight->SetIntensity(70.f);
	HeldLight->SetAttenuationRadius(1500.f);
	HeldLight->SetOuterConeAngle(28.f);
	HeldLight->SetInnerConeAngle(10.f);
	HeldLight->SetLightColor(FLinearColor(1.f, .93f, .78f));
	HeldLight->SetCastShadows(false);
	HeldLight->SetVisibility(false);

	// the keychain flashlight: low on the left, a narrow warm beam (it casts shadows: it's the light in the dark rooms)
	Torch = CreateDefaultSubobject<USpotLightComponent>(TEXT("Torch"));
	Torch->SetupAttachment(Camera);
	Torch->SetRelativeLocation(FVector(12.f, -14.f, -12.f));
	Torch->SetIntensityUnits(ELightUnits::Candelas);
	Torch->SetIntensity(55.f);
	Torch->SetAttenuationRadius(1500.f);
	Torch->SetOuterConeAngle(24.f);
	Torch->SetInnerConeAngle(9.f);
	Torch->SetLightColor(FLinearColor(1.f, .94f, .82f));
	Torch->SetCastShadows(true);
	Torch->SetVolumetricScatteringIntensity(1.2f);
	Torch->SetSourceRadius(2.f);
	Torch->SetVisibility(false);

	PhotoCapture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("PhotoCapture"));
	PhotoCapture->SetupAttachment(Camera);
	PhotoCapture->bCaptureEveryFrame = false;
	PhotoCapture->bCaptureOnMovement = false;
	PhotoCapture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
	PhotoCapture->FOVAngle = 70.f;

	FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("Flash"));
	FlashLight->SetupAttachment(Camera);
	FlashLight->SetRelativeLocation(FVector(30, 0, 0));
	FlashLight->SetIntensity(0.f);
	FlashLight->SetAttenuationRadius(2500.f);
	FlashLight->SetCastShadows(false);
	FlashLight->SetLightColor(FLinearColor(1.f, .97f, .9f));

	UCharacterMovementComponent* M = GetCharacterMovement();
	M->MaxWalkSpeed = 360.f;
	M->JumpZVelocity = 420.f;
	M->AirControl = 0.4f;
	M->BrakingDecelerationWalking = 1800.f;
	M->GroundFriction = 9.f;
	// crouch low enough to crawl through an 80 cm duct
	M->GetNavAgentPropertiesRef().bCanCrouch = true;
	M->SetCrouchedHalfHeight(34.f);
	M->MaxWalkSpeedCrouched = 170.f;
	bUseControllerRotationYaw = true;
}

void ANSCharacter::BeginPlay()
{
	Super::BeginPlay();
	if (USoundBase* Hum = NS::Sound(TEXT("S_Hum"))) UGameplayStatics::SpawnSound2D(this, Hum, 0.5f);
	BuildViewModel();
	BuildInput();
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (UEnhancedInputLocalPlayerSubsystem* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Sub->AddMappingContext(IMC, 0);
		}
	}
}

// --------------------------------------------------------------------------------------------- input
static UInputAction* MakeAction(UObject* Outer, const TCHAR* Name, EInputActionValueType T)
{
	UInputAction* A = NewObject<UInputAction>(Outer, Name);
	A->ValueType = T;
	return A;
}

void ANSCharacter::BuildInput()
{
	if (IMC) return;
	IMC = NewObject<UInputMappingContext>(this, TEXT("IMC_Janitor"));
	IA_Move = MakeAction(this, TEXT("IA_Move"), EInputActionValueType::Axis2D);
	IA_Look = MakeAction(this, TEXT("IA_Look"), EInputActionValueType::Axis2D);
	IA_Jump = MakeAction(this, TEXT("IA_Jump"), EInputActionValueType::Boolean);
	IA_Interact = MakeAction(this, TEXT("IA_Interact"), EInputActionValueType::Boolean);
	IA_Use = MakeAction(this, TEXT("IA_Use"), EInputActionValueType::Boolean);
	IA_Sprint = MakeAction(this, TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	IA_SprintPad = MakeAction(this, TEXT("IA_SprintPad"), EInputActionValueType::Boolean);
	IA_Map = MakeAction(this, TEXT("IA_Map"), EInputActionValueType::Boolean);
	IA_Tool1 = MakeAction(this, TEXT("IA_Tool1"), EInputActionValueType::Boolean);
	IA_Tool2 = MakeAction(this, TEXT("IA_Tool2"), EInputActionValueType::Boolean);
	IA_Holster = MakeAction(this, TEXT("IA_Holster"), EInputActionValueType::Boolean);
	IA_Tool3 = MakeAction(this, TEXT("IA_Tool3"), EInputActionValueType::Boolean);
	IA_Crouch = MakeAction(this, TEXT("IA_Crouch"), EInputActionValueType::Boolean);
	IA_Aim = MakeAction(this, TEXT("IA_Aim"), EInputActionValueType::Boolean);
	IA_Torch = MakeAction(this, TEXT("IA_Torch"), EInputActionValueType::Boolean);
	IA_Pause = MakeAction(this, TEXT("IA_Pause"), EInputActionValueType::Boolean);

	auto Swz = [this](FEnhancedActionKeyMapping& M) {
		UInputModifierSwizzleAxis* S = NewObject<UInputModifierSwizzleAxis>(IMC);
		S->Order = EInputAxisSwizzle::YXZ;
		M.Modifiers.Add(S);
	};
	auto Neg = [this](FEnhancedActionKeyMapping& M) { M.Modifiers.Add(NewObject<UInputModifierNegate>(IMC)); };

	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Move, EKeys::W); Swz(M); }
	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Move, EKeys::S); Swz(M); Neg(M); }
	{ IMC->MapKey(IA_Move, EKeys::D); }
	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Move, EKeys::A); Neg(M); }
	// (a dead zone on both sticks: a worn stick that rests a little off centre would otherwise walk and turn you)
	auto Dead = [this](FEnhancedActionKeyMapping& M) {
		UInputModifierDeadZone* D = NewObject<UInputModifierDeadZone>(IMC);
		D->LowerThreshold = 0.2f;
		D->UpperThreshold = 1.f;
		D->Type = EDeadZoneType::Radial;
		M.Modifiers.Add(D);
	};
	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Move, EKeys::Gamepad_Left2D); Dead(M); }
	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Look, EKeys::Mouse2D); (void)M; }
	{ FEnhancedActionKeyMapping& M = IMC->MapKey(IA_Look, EKeys::Gamepad_Right2D); Dead(M);
	  UInputModifierScalar* Sc = NewObject<UInputModifierScalar>(IMC); Sc->Scalar = FVector(3.f, 3.f, 1.f); M.Modifiers.Add(Sc); }
	IMC->MapKey(IA_Jump, EKeys::SpaceBar);
	IMC->MapKey(IA_Jump, EKeys::Gamepad_FaceButton_Bottom);
	IMC->MapKey(IA_Interact, EKeys::E);
	IMC->MapKey(IA_Interact, EKeys::Gamepad_FaceButton_Left);
	IMC->MapKey(IA_Use, EKeys::LeftMouseButton);
	IMC->MapKey(IA_Use, EKeys::Gamepad_RightTrigger);
	IMC->MapKey(IA_Sprint, EKeys::LeftShift);
	IMC->MapKey(IA_SprintPad, EKeys::Gamepad_LeftThumbstick);    // (a click latches it: hard to hold L3 and steer)
	IMC->MapKey(IA_Tool1, EKeys::One);
	IMC->MapKey(IA_Tool2, EKeys::Two);
	IMC->MapKey(IA_Tool3, EKeys::Three);
	IMC->MapKey(IA_Holster, EKeys::Four);
	IMC->MapKey(IA_Tool1, EKeys::Gamepad_DPad_Left);	// the d-pad picks tools on a controller (same as the web build)
	IMC->MapKey(IA_Tool2, EKeys::Gamepad_DPad_Up);
	IMC->MapKey(IA_Tool3, EKeys::Gamepad_DPad_Right);
	IMC->MapKey(IA_Holster, EKeys::Gamepad_DPad_Down);
	IMC->MapKey(IA_Crouch, EKeys::C);
	IMC->MapKey(IA_Crouch, EKeys::LeftControl);
	IMC->MapKey(IA_Crouch, EKeys::Gamepad_RightThumbstick);
	IMC->MapKey(IA_Map, EKeys::M);
	IMC->MapKey(IA_Map, EKeys::Gamepad_Special_Left);      // (the View button)
	IMC->MapKey(IA_Aim, EKeys::RightMouseButton);
	IMC->MapKey(IA_Aim, EKeys::Gamepad_LeftTrigger);
	IMC->MapKey(IA_Torch, EKeys::F);
	IMC->MapKey(IA_Torch, EKeys::Gamepad_FaceButton_Top);
	IMC->MapKey(IA_Pause, EKeys::Escape);
	IMC->MapKey(IA_Pause, EKeys::P);
	IMC->MapKey(IA_Pause, EKeys::Gamepad_Special_Right);   // (the Menu / Start button)
}

void ANSCharacter::SetupPlayerInputComponent(UInputComponent* PIC)
{
	Super::SetupPlayerInputComponent(PIC);
	BuildInput();
	UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PIC);
	if (!EIC) return;
	EIC->BindAction(IA_Move, ETriggerEvent::Triggered, this, &ANSCharacter::Move);
	EIC->BindAction(IA_Look, ETriggerEvent::Triggered, this, &ANSCharacter::Look);
	EIC->BindAction(IA_Jump, ETriggerEvent::Started, this, &ACharacter::Jump);
	EIC->BindAction(IA_Jump, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
	EIC->BindAction(IA_Interact, ETriggerEvent::Started, this, &ANSCharacter::InteractPressed);
	EIC->BindAction(IA_Use, ETriggerEvent::Started, this, &ANSCharacter::UseStarted);
	EIC->BindAction(IA_Use, ETriggerEvent::Completed, this, &ANSCharacter::UseStopped);
	EIC->BindAction(IA_Sprint, ETriggerEvent::Started, this, &ANSCharacter::SprintOn);
	EIC->BindAction(IA_Sprint, ETriggerEvent::Completed, this, &ANSCharacter::SprintOff);
	EIC->BindAction(IA_SprintPad, ETriggerEvent::Started, this, &ANSCharacter::SprintLatch);
	EIC->BindAction(IA_Map, ETriggerEvent::Started, this, &ANSCharacter::MapOn);
	EIC->BindAction(IA_Map, ETriggerEvent::Completed, this, &ANSCharacter::MapOff);
	EIC->BindAction(IA_Tool1, ETriggerEvent::Started, this, &ANSCharacter::Tool1);
	EIC->BindAction(IA_Tool2, ETriggerEvent::Started, this, &ANSCharacter::Tool2);
	EIC->BindAction(IA_Holster, ETriggerEvent::Started, this, &ANSCharacter::Holster);
	EIC->BindAction(IA_Tool3, ETriggerEvent::Started, this, &ANSCharacter::Tool3);
	EIC->BindAction(IA_Crouch, ETriggerEvent::Started, this, &ANSCharacter::ToggleCrouch);
	EIC->BindAction(IA_Aim, ETriggerEvent::Started, this, &ANSCharacter::AimOn);
	EIC->BindAction(IA_Aim, ETriggerEvent::Completed, this, &ANSCharacter::AimOff);
	EIC->BindAction(IA_Torch, ETriggerEvent::Started, this, &ANSCharacter::ToggleTorch);
	EIC->BindAction(IA_Pause, ETriggerEvent::Started, this, &ANSCharacter::PausePressed);
}

void ANSCharacter::PausePressed()
{
	// the map's up: Esc puts it away first
	if (UNSStory* S = UNSStory::Get(this); S && S->bBigMap) { S->bBigMap = false; return; }
	if (ANSPlayerController* PC = Cast<ANSPlayerController>(Controller)) PC->OpenPause();
}

void ANSCharacter::Move(const FInputActionValue& V)
{
	if (bInputLocked || CineT > 0.f || !Controller || HideSpot.IsValid() || Blend.IsValid()) return;
	const FVector2D In = V.Get<FVector2D>();
	MoveIn = FMath::Max(MoveIn, In.Y);       // (sprinting needs you going forward-ish)
	const FRotator Yaw(0, Controller->GetControlRotation().Yaw, 0);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), In.Y);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), In.X);
}

void ANSCharacter::Look(const FInputActionValue& V)
{
	if (bInputLocked || CineT > 0.f) return;
	const FVector2D In = V.Get<FVector2D>();
	// through the lens the view turns slower (the same sweep on screen)
	const float K = 0.5f * FMath::Lerp(1.f, PhotoFov() / 70.f, ZoomAmt) ;
	AddControllerYawInput(In.X * K);
	// inverted (Dustin, Dec 31): push forward / mouse up looks down, pull back looks up
	AddControllerPitchInput(In.Y * K);
	LookSway += In * 0.05f;
}

void ANSCharacter::InteractPressed()
{
	if (bInputLocked) return;
	// in a locker, E always means "step out", whatever you're looking at
	if (ANSHideCloset* Spot = HideSpot.Get()) { Spot->Leave(this); return; }
	// reading something: E puts it down
	if (UNSStory* S = UNSStory::Get(this); S && S->IsReading()) { S->StopReading(); return; }
	if (Blend.IsValid()) { StopBlending(); return; }
	if (Focus)
	{
		if (INSInteractable* I = Cast<INSInteractable>(Focus))
		{
			if (I->CanInteract(this)) I->Interact(this);
		}
	}
}

void ANSCharacter::UseStarted()
{
	if (bInputLocked) return;
	bUseHeld = true;
	UNSStory* S = UNSStory::Get(this);
	if (S && S->Equipped == ENSTool::Polaroid) TakePhoto();
	if (S && S->Equipped == ENSTool::TapeLight) PlaceTapeLight();
}

void ANSCharacter::PlaceTapeLight()
{
	UNSStory* S = UNSStory::Get(this);
	FHitResult H;
	const FVector From = Camera->GetComponentLocation();
	FCollisionQueryParams Q(TEXT("NSTape"), false, this);
	if (!S || !GetWorld()->LineTraceSingleByChannel(H, From, From + Camera->GetForwardVector() * 320.f, ECC_Visibility, Q))
	{
		if (S) S->Toast(TEXT("Nothing to stick it to. Get closer to a wall or the floor."), FLinearColor(1, 1, 1), 2.f);
		return;
	}
	// stuck flat to the surface, shining straight out of it
	const FTransform Xf(H.ImpactNormal.Rotation(), H.ImpactPoint + H.ImpactNormal * 3.f);
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (GetWorld()->SpawnActor<ANSTapeLight>(ANSTapeLight::StaticClass(), Xf, P))
	{
		S->OwnedTools.Remove(ENSTool::TapeLight);
		S->Equip(ENSTool::None);
		S->Toast(TEXT("Stuck it up. Somebody's going to wonder who did that."), FLinearColor(.8f, 1.f, .8f), 3.f);
	}
}

void ANSCharacter::UseStopped() { bUseHeld = false; }

// --------------------------------------------------------------------------------------------- the keychain light
bool ANSCharacter::IsTorchOn() const
{
	const UNSStory* S = UNSStory::Get(this);
	return S && S->bTorchOn && S->HasKeyRing();
}

void ANSCharacter::ToggleTorch()
{
	if (bInputLocked) return;
	UNSStory* S = UNSStory::Get(this);
	if (!S) return;
	if (!S->HasKeyRing())
	{
		S->Toast(TEXT("You don't have a flashlight."), FLinearColor(1, 1, 1), 1.5f);
		return;
	}
	S->bTorchOn = !S->bTorchOn;
	NS::Play2D(this, TEXT("S_Click"), 0.6f, S->bTorchOn ? 1.f : 0.85f);
}

bool ANSCharacter::TorchSpot(FVector& Out) const
{
	if (!Torch) return false;
	FHitResult H;
	FCollisionQueryParams Q(TEXT("NSTorchSpot"), false, this);
	const FVector From = Torch->GetComponentLocation();
	if (!GetWorld()->LineTraceSingleByChannel(H, From, From + Torch->GetForwardVector() * 1400.f, ECC_Visibility, Q)) return false;
	Out = H.ImpactPoint + H.ImpactNormal * 4.f;
	return true;
}

void ANSCharacter::Tool1() { if (UNSStory* S = UNSStory::Get(this)) S->Equip(S->OwnedTools.Contains(ENSTool::MopDriver) ? ENSTool::MopDriver : ENSTool::Mop); }
void ANSCharacter::Tool3() { if (UNSStory* S = UNSStory::Get(this)) S->Equip(ENSTool::TapeLight); }
void ANSCharacter::Tool2() { if (UNSStory* S = UNSStory::Get(this)) S->Equip(ENSTool::Polaroid); }
void ANSCharacter::Holster() { if (UNSStory* S = UNSStory::Get(this)) S->Equip(ENSTool::None); }

// --------------------------------------------------------------------------------------------- sneaking
bool ANSCharacter::IsHiddenFromGuards() const
{
	if (HideSpot.IsValid()) return true;
	const ANSMission* M = ANSMission::Get(this);
	return M && M->IsInDuct(GetActorLocation());
}

void ANSCharacter::HideIn(ANSHideCloset* Spot)
{
	HideSpot = Spot;
	if (UNSStory* S = UNSStory::Get(this)) S->Toast(TEXT("Hidden. E to step out."), FLinearColor(.6f, 1.f, .8f), 2.5f);
}

void ANSCharacter::LeaveHide()
{
	HideSpot.Reset();
}

void ANSCharacter::BlendIn(ANSBlendSpot* Spot)
{
	if (!Spot) return;
	if (bIsCrouched) UnCrouch();
	Blend = Spot;
	SetActorLocation(Spot->StandPoint(), false, nullptr, ETeleportType::TeleportPhysics);
	GetCharacterMovement()->StopMovementImmediately();
	if (Controller) Controller->SetControlRotation(FRotator(Spot->LookPitch, Spot->GetActorRotation().Yaw, 0));
	if (UNSStory* S = UNSStory::Get(this)) S->Toast(Spot->Doing + TEXT(". Look around all you like. E to stop."), FLinearColor(.6f, 1.f, .8f), 2.5f);
}

void ANSCharacter::StopBlending()
{
	ANSBlendSpot* Spot = Blend.Get();
	Blend.Reset();
	if (Spot) SetActorLocation(Spot->LeavePoint(), false, nullptr, ETeleportType::TeleportPhysics);
}

float ANSCharacter::PhotoFov() const
{
	return FMath::Lerp(70.f, 16.f, ZoomAmt);
}

void ANSCharacter::ToggleCrouch()
{
	if (bInputLocked || HideSpot.IsValid() || Blend.IsValid()) return;
	if (bIsCrouched || GetCharacterMovement()->bWantsToCrouch) UnCrouch();     // stands once there's headroom
	else Crouch();
}

void ANSCharacter::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	CamZ += HalfHeightAdjust;           // the capsule dropped; keep the eye where it was and ease it down
}

void ANSCharacter::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	CamZ -= HalfHeightAdjust;
}

void ANSCharacter::OpenLaptop()
{
	if (ANSPlayerController* PC = Cast<ANSPlayerController>(GetController())) PC->OpenLaptop();
}

// --------------------------------------------------------------------------------------------- view model
void ANSCharacter::BuildViewModel()
{
	auto Hide = [](UStaticMeshComponent* C) {
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->bHiddenInSceneCapture = true;
		C->SetOnlyOwnerSee(true);
	};
	// Mop: held diagonally, grip in the right glove low on the right, head out ahead on the floor
	// the mesh's pivot is its grip; slide it down so this (upper, right) hand holds it near the top of the handle
	UStaticMeshComponent* Mop = NS::Part(this, MopRoot, TEXT("VM_Mop"), NS::Mesh(TEXT("SM_Mop")),
		FVector(0, 0, -95.f), FRotator(0, 0, 0), FVector(1.f));
	Hide(Mop);
	UStaticMeshComponent* GR = NS::Part(this, MopRoot, TEXT("VM_GloveR"), NS::Mesh(TEXT("SM_Glove")),
		FVector(0, 0, 0), FRotator(0, 0, 0), FVector(.75f));
	Hide(GR);
	UStaticMeshComponent* GL = NS::Part(this, MopRoot, TEXT("VM_GloveL"), NS::Mesh(TEXT("SM_Glove")),
		FVector(0, 0, -34.f), FRotator(0, 0, 0), FVector(.75f, -.75f, .75f));
	Hide(GL);
	// Mop-Driver: a screwdriver taped to the mop head end, pointing out past it
	DriverPart = NS::Part(this, MopRoot, TEXT("VM_Driver"), NS::Mesh(TEXT("SM_Screwdriver")),
		FVector(0, 0, -158.f), FRotator(-90.f, 0, 0), FVector(1.3f));
	Hide(DriverPart);
	UStaticMeshComponent* DriverTape = NS::Part(this, MopRoot, TEXT("VM_DriverTape"), NS::Shape(TEXT("Cylinder")),
		FVector(0, 0, -140.f), FRotator::ZeroRotator, FVector(0.07f, 0.07f, 0.09f));
	DriverTape->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("A9B0B8")), 0.4f));
	Hide(DriverTape);
	DriverTape->AttachToComponent(DriverPart, FAttachmentTransformRules::KeepWorldTransform);
	// Tape Light: the taped flashlight in the right glove
	UStaticMeshComponent* TL = NS::Part(this, LightRoot, TEXT("VM_TapeLight"), NS::Mesh(TEXT("SM_TapeLight")),
		FVector(4, 0, 0), FRotator::ZeroRotator, FVector(1.2f));
	Hide(TL);
	UStaticMeshComponent* TG = NS::Part(this, LightRoot, TEXT("VM_TapeGlove"), NS::Mesh(TEXT("SM_Glove")),
		FVector(-2, 0, 0), FRotator(0, 0, 90), FVector(.75f));
	Hide(TG);
	// Polaroid: the taped-up camera (SM_PolaroidHeld), held in both hands at chest height
	UStaticMeshComponent* Cam = NS::Part(this, CamRoot, TEXT("VM_Polaroid"), NS::Mesh(TEXT("SM_PolaroidHeld")), FVector::ZeroVector);
	Hide(Cam);
	UStaticMeshComponent* CR = NS::Part(this, CamRoot, TEXT("VM_CamGloveR"), NS::Mesh(TEXT("SM_Glove")),
		FVector(-2, 12.f, -2.f), FRotator(0, 0, 0), FVector(.6f));
	Hide(CR);
	UStaticMeshComponent* CL = NS::Part(this, CamRoot, TEXT("VM_CamGloveL"), NS::Mesh(TEXT("SM_Glove")),
		FVector(-2, -12.f, -2.f), FRotator(0, 0, 0), FVector(.6f, -.6f, .6f));
	Hide(CL);
}

float ANSCharacter::MopCrowd(const FVector& RelLoc, const FRotator& RelRot) const
{
	// where the mop's head would be (the handle runs down the mop's local -Z, ~1.8 m from the grip) and the middle of
	// the handle; sweep from the eye to each. Floors don't count (the head's meant to be on the floor).
	const FTransform Mop = FTransform(RelRot, RelLoc) * ViewRoot->GetComponentTransform();
	const FVector Eye = Camera->GetComponentLocation();
	FCollisionObjectQueryParams Objs;
	Objs.AddObjectTypesToQuery(ECC_WorldStatic);
	Objs.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objs.AddObjectTypesToQuery(ECC_Pawn);
	Objs.AddObjectTypesToQuery(ECC_PhysicsBody);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(MopCrowd), false, this);
	float Crowd = 0.f;
	for (const float Along : { 95.f, 175.f })
	{
		FVector To = Mop.TransformPosition(FVector(0, 0, -Along));
		To.Z = FMath::Max(To.Z, GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 30.f);
		TArray<FHitResult> Hits;
		GetWorld()->SweepMultiByObjectType(Hits, Eye, To, FQuat::Identity, Objs, FCollisionShape::MakeSphere(6.f), Q);
		for (const FHitResult& H : Hits)
		{
			if (H.ImpactNormal.Z > 0.7f || H.bStartPenetrating) continue;
			const AActor* A = H.GetActor();
			if (!A || A == this || A->IsA<ANSPickup>()) continue;
			Crowd = FMath::Max(Crowd, FMath::Clamp((1.f - H.Time) * 1.6f, 0.f, 1.f));
			break;
		}
	}
	return Crowd;
}

void ANSCharacter::UpdateViewModel(float Dt)
{
	const UNSStory* S = UNSStory::Get(this);
	const ENSTool Tool = S ? S->Equipped : ENSTool::None;
	const float Speed = GetVelocity().Size2D();
	BobAmt = FMath::FInterpTo(BobAmt, GetCharacterMovement()->IsMovingOnGround() ? FMath::Clamp(Speed / 400.f, 0.f, 1.4f) : 0.f, Dt, 8.f);
	const float PrevBob = BobT;
	BobT += Dt * (Speed > 10.f ? (bSprint ? 13.f : 9.5f) : 2.f);
	if (Speed > 40.f && GetCharacterMovement()->IsMovingOnGround() && FMath::FloorToInt(PrevBob / PI) != FMath::FloorToInt(BobT / PI))
	{
		static const TCHAR* Steps[] = { TEXT("S_Step0"), TEXT("S_Step1"), TEXT("S_Step2") };
		NS::Play2D(this, Steps[FMath::RandRange(0, 2)], 0.35f, FMath::FRandRange(0.9f, 1.1f));
	}
	ScrubAmt = FMath::FInterpTo(ScrubAmt, (bScrubbing || bMoppingFloor) ? 1.f : 0.f, Dt, 10.f);
	ScrubT += Dt * 9.f * ScrubAmt;
	PickupDip = FMath::Max(0.f, PickupDip - Dt * 2.5f);
	Snap = FMath::Max(0.f, Snap - Dt * 3.f);
	LookSway = FMath::Vector2DInterpTo(LookSway, FVector2D::ZeroVector, Dt, 7.f);

	// swapping tools: the old one dips out of view, the new one comes up
	if (Tool != ShownTool)
	{
		SwapDown = FMath::FInterpTo(SwapDown, 1.f, Dt, 14.f);
		if (SwapDown > 0.93f || ShownTool == ENSTool::None) ShownTool = Tool;
	}
	else SwapDown = FMath::FInterpTo(SwapDown, 0.f, Dt, 10.f);
	const bool bMopShown = ShownTool == ENSTool::Mop || ShownTool == ENSTool::MopDriver;
	// (in a locker the mop would poke out through the slats: down it goes; the Polaroid stays up for photos from cover)
	const bool bMopInLocker = IsInLocker() && (ShownTool == ENSTool::Mop || ShownTool == ENSTool::MopDriver);
	LowerAmt = FMath::FInterpTo(LowerAmt, ShownTool == ENSTool::None || KneelAmt > 0.1f || bMopInLocker ? 1.f : 0.f, Dt, 9.f);
	const bool bUp = LowerAmt < 0.95f;
	MopRoot->SetVisibility(bMopShown && bUp, true);
	if (DriverPart) DriverPart->SetVisibility(ShownTool == ENSTool::MopDriver && bUp, true);
	CamRoot->SetVisibility(ShownTool == ENSTool::Polaroid && bUp && ZoomAmt < 0.35f, true);
	LightRoot->SetVisibility(ShownTool == ENSTool::TapeLight && bUp, true);
	HeldLight->SetVisibility(ShownTool == ENSTool::TapeLight && bUp);

	const float Down = (LowerAmt + SwapDown * 0.9f + PickupDip * 0.5f);
	const FVector Bob(0, FMath::Sin(BobT) * 1.2f * BobAmt, -FMath::Abs(FMath::Cos(BobT)) * 1.4f * BobAmt);
	const FVector Sway(0, -LookSway.X * 2.f, -LookSway.Y * 2.f);
	ViewRoot->SetRelativeLocation(Bob + Sway + FVector(0, 0, -45.f * Down));
	ViewRoot->SetRelativeRotation(FRotator(-LookSway.Y * 2.f, LookSway.X * 2.f, 0));

	// mop: grip low right, handle leaning forward-left, head far ahead near the floor; scrubbing sweeps it side to side
	const float Sx = FMath::Sin(ScrubT) * ScrubAmt;
	// (pitch > 0 swings the head end, local -Z, forward and down; 38 degrees puts it on the floor ~1 m ahead)
	// (view-model space, not physically true: the head sits ~20 degrees under the crosshair so it stays on screen)
	// reaching up with the Mop-Driver: the head end swings up toward the vent and twists while unscrewing
	ReachAmt = FMath::FInterpTo(ReachAmt, ReachVent && ShownTool == ENSTool::MopDriver ? 1.f : 0.f, Dt, 6.f);
	TwistT += Dt * (bUnscrewing ? 9.f : 0.f);
	const float Twist = bUnscrewing ? FMath::Sin(TwistT) * 35.f : 0.f;
	const FVector MopLoc = FMath::Lerp(FVector(42.f + 8.f * ScrubAmt, 24.f + Sx * 6.f, -16.f), FVector(30.f, 18.f, -34.f), ReachAmt);
	const FRotator MopRot = FMath::Lerp(FRotator(79.f - ScrubAmt * 2.f, -8.f + Sx * 12.f, Sx * 8.f), FRotator(122.f, -6.f, Twist), ReachAmt);
	// (Dec 31) a wall, a person, a machine in the way: draw the mop in and stand it up instead of poking through
	CrowdAmt = FMath::FInterpTo(CrowdAmt, bMopShown && bUp ? MopCrowd(MopLoc, MopRot) : 0.f, Dt, 12.f);
	MopRoot->SetRelativeLocation(FMath::Lerp(MopLoc, FVector(14.f, 26.f, -26.f), CrowdAmt));
	MopRoot->SetRelativeRotation(FMath::Lerp(MopRot, FRotator(12.f, -14.f, 4.f), CrowdAmt));
	// tape light: held out front right, beam along the view
	LightRoot->SetRelativeLocation(FVector(40.f, 20.f, -22.f));
	LightRoot->SetRelativeRotation(FRotator(2.f, -4.f, 0));
	// camera: centred, lifted, with a kick on snap
	CamRoot->SetRelativeLocation(FVector(52.f - Snap * 5.f, 15.f, -25.f + Snap * 2.f));
	CamRoot->SetRelativeRotation(FRotator(-8.f + Snap * 6.f, 0, 0));
}

// --------------------------------------------------------------------------------------------- tick
void ANSCharacter::UpdateFocus()
{
	Focus = nullptr;
	FocusComp = nullptr;
	FocusPrompt = FText::GetEmpty();
	ScrubTarget = nullptr;
	FHitResult Hit;
	const FVector From = Camera->GetComponentLocation();
	const FVector Dir = Camera->GetForwardVector();
	FCollisionQueryParams Q(TEXT("NSFocus"), false, this);
	if (GetWorld()->SweepSingleByChannel(Hit, From, From + Dir * 260.f, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(6.f), Q))
	{
		AActor* A = Hit.GetActor();
		FocusComp = Hit.GetComponent();
		if (A && A->Implements<UNSInteractable>())
		{
			INSInteractable* I = Cast<INSInteractable>(A);
			if (I && I->CanInteract(this)) { Focus = A; FocusPrompt = I->GetPrompt(this); }
		}
	}
	// vents: their blocker lets eyes (the Visibility channel) through so you can see past a grille, so look for one
	// with a body-blocking trace too (Dec 31: the bank's vents couldn't be opened)
	if (!Focus)
	{
		FHitResult VH;
		if (GetWorld()->SweepSingleByChannel(VH, From, From + Dir * 260.f, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(6.f), Q)
			&& (!Hit.bBlockingHit || VH.Distance <= Hit.Distance + 5.f))
		{
			if (ANSDuctVent* DV = Cast<ANSDuctVent>(VH.GetActor()); DV && DV->CanInteract(this))
			{
				Focus = DV;
				FocusComp = VH.GetComponent();
				FocusPrompt = DV->GetPrompt(this);
			}
		}
	}
	// things you use by standing at them (a phone booth, a bench, a ladder): the nearest one you're facing
	if (!Focus)
	{
		float Best = 0.f;
		for (TActorIterator<ANSProxSpot> It(GetWorld()); It; ++It)
		{
			const float Sc = It->FocusScore(this, From, Dir);
			if (Sc > Best && It->CanInteract(this)) { Best = Sc; Focus = *It; }
		}
		if (Focus) FocusPrompt = Cast<INSInteractable>(Focus)->GetPrompt(this);
	}
	// high things: vents are out of arm's reach, but not out of Mop-Driver reach
	const UNSStory* S = UNSStory::Get(this);
	ReachVent = nullptr;
	if (!Focus)
	{
		FHitResult HH;
		if (GetWorld()->LineTraceSingleByChannel(HH, From, From + Dir * 480.f, ECC_Visibility, Q))
		{
			if (ANSVent* V = Cast<ANSVent>(HH.GetActor()))
			{
				if (!V->IsOpen())
				{
					if (S && S->Equipped == ENSTool::MopDriver) ReachVent = V;
					else if (S && S->Items.FindRef(TEXT("Screwdriver")) > 0 && S->HasMop()) FocusPrompt = FText::FromString(TEXT("Way up there. A screwdriver on a long handle would reach..."));
					else FocusPrompt = FText::FromString(TEXT("A vent. The screws are way out of reach."));
				}
			}
		}
	}
	// the mop reaches the floor ahead: look for any mess within reach in front of us
	if (S && S->MopInHand())
	{
		float Best = 1e9f;
		for (TActorIterator<ANSPoop> It(GetWorld()); It; ++It)
		{
			if (It->IsClean()) continue;
			const FVector To = It->GetActorLocation() - GetActorLocation();
			const float D = To.Size2D();
			if (D > 230.f || FMath::Abs(To.Z + 90.f) > 160.f) continue;      // (on this floor: the mop doesn't reach through it)
			const float Facing = FVector::DotProduct(To.GetSafeNormal2D(), Dir.GetSafeNormal2D());
			if (Facing < 0.55f) continue;
			if (D < Best) { Best = D; ScrubTarget = *It; }
		}
	}
}

void ANSCharacter::Tick(float Dt)
{
	Super::Tick(Dt);
	TickSprint(Dt);
	{
		// the lens: only with the Polaroid in hand, not while talking at a grate or in a cutscene
		const UNSStory* St = UNSStory::Get(this);
		const bool bWant = bAimHeld && St && St->Equipped == ENSTool::Polaroid && !bInputLocked && CineT <= 0.f && !bKneel;
		ZoomAmt = FMath::FInterpTo(ZoomAmt, bWant ? 1.f : 0.f, Dt, bWant ? 7.f : 10.f);
		if (ZoomAmt < 0.002f) ZoomAmt = 0.f;
		// (sprinting widens the view a touch: speed you can feel)
		Camera->SetFieldOfView(FMath::Lerp(88.f + 8.f * NS::Smooth(SprintAmt), 20.f, NS::Smooth(ZoomAmt)));
		if (ZoomAmt > 0.f) { GetCharacterMovement()->MaxWalkSpeed = 150.f; bSprint = false; }
		if (UNSStory* Sw = UNSStory::Get(this)) Sw->ZoomAmt = ZoomAmt;
	}
	UpdateFocus();
	if (CineT > 0.f)
	{
		CineT -= Dt;
		if (CineTarget.IsValid() && Controller)
		{
			const FVector At = CineTarget->GetActorLocation() + FVector(0, 0, 120.f);
			const FRotator Want = (At - Camera->GetComponentLocation()).Rotation();
			Controller->SetControlRotation(FMath::RInterpTo(Controller->GetControlRotation(), Want, Dt, 3.5f));
		}
	}
	if (WalkT > 0.f && Controller && !HideSpot.IsValid())
	{
		WalkT -= Dt;
		const FRotator Yaw(0, Controller->GetControlRotation().Yaw, 0);
		AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), WalkIn.Y);
		AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), WalkIn.X);
	}
	// crouched at a grate: the view drops toward the floor and holds on the eyes
	KneelAmt = FMath::FInterpTo(KneelAmt, bKneel ? 1.f : 0.f, Dt, bKneel ? 4.f : 6.f);
	// ...and leans in until the grate is about a metre off
	const float Lean = bKneel ? FMath::Clamp(FVector::Dist2D(GetActorLocation(), KneelLook) - 105.f, 0.f, 95.f) : KneelLean;
	KneelLean = Lean;
	CamZ = FMath::FInterpTo(CamZ, bIsCrouched ? 20.f : (Blend.IsValid() ? 66.f - Blend->EyeDrop : 66.f), Dt, 9.f);
	// running: the head bobs and sways with the stride
	const float RunBob = SprintAmt * GetCharacterMovement()->IsMovingOnGround();
	Camera->SetRelativeLocation(FVector(Lean * NS::Smooth(KneelAmt), FMath::Sin(BobT) * 2.2f * RunBob,
		CamZ - (bIsCrouched ? 20.f : 74.f) * NS::Smooth(KneelAmt) + FMath::Abs(FMath::Cos(BobT)) * 3.2f * RunBob - 1.6f * RunBob));
	if (bKneel && Controller)
	{
		const FRotator Want = (KneelLook - Camera->GetComponentLocation()).Rotation();
		Controller->SetControlRotation(FMath::RInterpTo(Controller->GetControlRotation(), Want, Dt, 5.f));
	}
	bScrubbing = bUseHeld && ScrubTarget && !bInputLocked;
	if (bScrubbing) ScrubTarget->Scrub(Dt);
	UNSStory* StM = UNSStory::Get(this);
	const bool bMopIn = StM && (StM->Equipped == ENSTool::Mop || StM->Equipped == ENSTool::MopDriver);
	bMoppingFloor = bUseHeld && bMopIn && !ScrubTarget && !ReachVent && !bInputLocked && !bKneel;
	if (bMoppingFloor) { GetCharacterMovement()->MaxWalkSpeed = 170.f; bSprint = false; }
	bUnscrewing = bUseHeld && ReachVent && !bInputLocked && !bScrubbing;
	if (bUnscrewing) ReachVent->Unscrew(Dt);
	// the meter under the crosshair
	ActionProgress = -1.f;
	if (ReachVent) { ActionProgress = ReachVent->Progress; ActionLabel = FText::FromString(bUnscrewing ? TEXT("Unscrewing...") : TEXT("Hold  LMB  to unscrew")); }
	else if (ScrubTarget && !Focus) { ActionProgress = 1.f - ScrubTarget->Dirt; ActionLabel = FText::FromString(bScrubbing ? TEXT("Scrub scrub scrub...") : TEXT("Hold  LMB  to mop")); }
	else if (!Focus && bMopIn)
	{
		ANSMission* Mi = ANSMission::Get(this);
		if (Mi && Mi->IsTrespassing(GetActorLocation())) { ActionProgress = 0.f; ActionLabel = FText::FromString(bMoppingFloor ? TEXT("Mopping. Nothing to see here.") : TEXT("Hold  LMB  to mop  (look busy)")); }
	}
	UpdateViewModel(Dt);
	if (Torch) Torch->SetVisibility(IsTorchOn());
	PhotoCooldown = FMath::Max(0.f, PhotoCooldown - Dt);
	FlashLight->SetIntensity(FMath::Max(0.f, FlashLight->Intensity - Dt * 110000.f));
}

// --------------------------------------------------------------------------------------------- the map
// hold M to hold the map up big (a tap flips it: up until you tap again)
void ANSCharacter::MapOn()
{
	if (UNSStory* S = UNSStory::Get(this)) { S->bBigMap = !S->bBigMap; MapPressT = GetWorld()->GetTimeSeconds(); }
}

void ANSCharacter::MapOff()
{
	// held for a while: let go and it drops back down
	if (UNSStory* S = UNSStory::Get(this)) if (S->bBigMap && GetWorld()->GetTimeSeconds() - MapPressT > 0.35f) S->bBigMap = false;
}

// --------------------------------------------------------------------------------------------- sprinting
void ANSCharacter::TickSprint(float Dt)
{
	UCharacterMovementComponent* M = GetCharacterMovement();
	const float Speed = GetVelocity().Size2D();
	if (WalkT > 0.f) MoveIn = FMath::Max(MoveIn, WalkIn.Y);
	const bool bWant = (bSprintHeld || bSprintLatch) && !bInputLocked && !bIsCrouched && !HideSpot.IsValid() && !Blend.IsValid() && CineT <= 0.f;
	// the controller's latch lets go once you stop
	if (bSprintLatch && MoveIn < 0.2f && Speed < 120.f) bSprintLatch = false;
	if (bWinded && Stamina >= 0.4f) bWinded = false;
	const bool bCan = bWant && !bWinded && MoveIn > 0.2f;
	bSprint = M->IsMovingOnGround() ? bCan : (bSprint && bCan);      // (no starting a sprint in mid-air)
	MoveIn = 0.f;
	if (bSprint && Speed > 300.f)
	{
		Stamina -= Dt / 6.f;
		SinceSprint = 0.f;
		if (Stamina <= 0.f)
		{
			Stamina = 0.f;
			bWinded = true;
			bSprint = false;
			bSprintLatch = false;
			BreathT = 0.f;
		}
	}
	else
	{
		SinceSprint += Dt;
		// it comes back once you ease off, quicker standing still
		if (SinceSprint > 0.7f) Stamina = FMath::Min(1.f, Stamina + Dt * (Speed < 30.f ? 0.32f : 0.2f));
	}
	SprintAmt = FMath::FInterpTo(SprintAmt, bSprint && Speed > 300.f ? 1.f : 0.f, Dt, 5.f);
	M->MaxWalkSpeed = bSprint ? SprintSpeed : bWinded ? 300.f : WalkSpeed;
	// winded: puffing for breath
	if (bWinded || (Stamina < 0.25f && SinceSprint < 2.5f))
	{
		BreathT -= Dt;
		if (BreathT <= 0.f)
		{
			NS::Play2D(this, TEXT("S_Breath"), bWinded ? 0.45f : 0.25f, FMath::FRandRange(0.94f, 1.06f));
			BreathT = bWinded ? 0.8f : 1.1f;
		}
	}
}

// --------------------------------------------------------------------------------------------- photos
void ANSCharacter::TakePhoto()
{
	UNSStory* S = UNSStory::Get(this);
	if (!S || PhotoCooldown > 0.f) return;
	PhotoCooldown = 1.2f;
	Snap = 1.f;
	NS::Play2D(this, TEXT("S_Shutter"), 0.9f);

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(this, 512, 512, RTF_RGBA8);
	PhotoCapture->TextureTarget = RT;
	// through the lens: zoomed in, and no flash (it wouldn't reach that far anyway, and nobody sees it go off)
	const bool bLens = IsLensUp();
	const float Fov = PhotoFov();
	const float Reach = 70.f / Fov;           // how much bigger things are in the frame than in a normal photo
	PhotoCapture->FOVAngle = Fov;
	PhotoCapture->SetWorldLocationAndRotation(Camera->GetComponentLocation(), Camera->GetComponentRotation());
	// the flash: light the scene for the capture. From cover (a duct, a locker) nobody sees it, and it's a soft fill
	// that starts past the bars in front of you, so the grille doesn't flare white and whoever's beyond it is lit
	const bool bFromCover = IsHiddenFromGuards();
	FlashLight->SetRelativeLocation(FVector(bFromCover ? 130.f : 30.f, 0, 0));
	FlashLight->SetIntensity(bLens ? 0.f : bFromCover ? 9000.f : 22000.f);
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) It->PrepareForPhoto();
	PhotoCapture->CaptureScene();

	// is the boss in the picture?
	bool bAlien = false, bBoss = false;
	const FVector Eye = Camera->GetComponentLocation();
	const FVector Fwd = Camera->GetForwardVector();
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		const FVector Chest = It->Capsule ? It->Capsule->GetComponentLocation() : It->GetActorLocation() + FVector(0, 0, 90.f);
		const FVector To = Chest - Eye;
		if (To.Size() > 3200.f * Reach) continue;
		if (FVector::DotProduct(To.GetSafeNormal(), Fwd) < FMath::Cos(FMath::DegreesToRadians(Fov * 0.486f))) continue;
		FHitResult H;
		FCollisionQueryParams Q(TEXT("NSPhoto"), false, this);
		if (GetWorld()->LineTraceSingleByChannel(H, Eye, Chest, ECC_Visibility, Q) && H.GetActor() != *It) continue;
		bAlien |= !It->bHuman;      // (people who really are people are just people)
		bBoss |= It->bBoss;
		if (!bLens) It->OnPhotographed(this);     // no flash through the lens: they never know
	}
	FNSPhoto P; P.Image = RT; P.bAlien = bAlien;
	S->Photos.Add(P);
	S->FlashT = bLens ? 0.f : bFromCover ? 0.2f : 1.f;
	S->ShowPhoto = S->Photos.Num() - 1;
	S->ShowPhotoT = bAlien ? 4.5f : 2.5f;
	// anything a quest is after in this one? (it goes on the quest board)
	UNSQuests* Q = UNSQuests::Get(this);
	const int32 Before = Q ? Q->NumPending() : 0;
	if (Q) Q->OnPhoto(S->ShowPhoto, Eye, Fwd, Fov * 0.44f, Reach);
	const bool bEvidence = Q && Q->NumPending() > Before;
	if (ANSMission* M = ANSMission::Get(this))
	{
		if (bBoss) M->OnBossPhoto();
		if (!bFromCover && !bLens) M->OnFlash(Eye, this);
	}
	if (bBoss && S->Stage == ENSStage::PhotoBoss)
	{
		S->SetStage(ENSStage::PostIt);
		// night one: he saw that. His executives come for the camera (an ANSChase the plant builder placed)
		ANSChase::Start(this, TEXT("plimpton"));
	}
	else if (bAlien && !bBoss) S->Toast(TEXT("...them TOO?!"), FLinearColor(.7f, 1.f, .6f), 3.f);
	else if (!bAlien && !bEvidence) S->Toast(TEXT("*click*"), FLinearColor(1, 1, 1), 1.5f);
}
