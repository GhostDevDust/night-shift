#include "NSQuestBoard.h"
#include "NSAssets.h"
#include "NSCharacter.h"
#include "NSPlayerController.h"
#include "NSQuests.h"
#include "NSStory.h"
#include "NSUI.h"
#include "Camera/CameraComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RenderDeferredCleanup.h"
#include "Slate/WidgetRenderer.h"

// A Plane (100x100, faces its +Z, texture U along +X, V along +Y) turned to face +X with the picture upright for
// someone looking at it from +X: U runs to the viewer's right (-Y), V runs down (-Z).
static FQuat FacePlusX() { return FMatrix(FVector(0, -1, 0), FVector(0, 0, -1), FVector(1, 0, 0), FVector::ZeroVector).ToQuat(); }
static FQuat FaceMinusX() { return FMatrix(FVector(0, 1, 0), FVector(0, 0, -1), FVector(-1, 0, 0), FVector::ZeroVector).ToQuat(); }
static void NoCollide(UPrimitiveComponent* C) { C->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
static constexpr float CanvasOff = 4.5f;   // the canvas's middle sits this far off the wall (when it's in its frame)

ANSQuestBoard::ANSQuestBoard()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	auto Mk = [this](const TCHAR* N, USceneComponent* P) {
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(N);
		C->SetupAttachment(P);
		return C;
	};
	FrameTop = Mk(TEXT("FrameTop"), RootComponent);
	FrameBottom = Mk(TEXT("FrameBottom"), RootComponent);
	FrameLeft = Mk(TEXT("FrameLeft"), RootComponent);
	FrameRight = Mk(TEXT("FrameRight"), RootComponent);
	LampArm = Mk(TEXT("LampArm"), RootComponent);
	LampShade = Mk(TEXT("LampShade"), RootComponent);
	Spin = CreateDefaultSubobject<USceneComponent>(TEXT("Spin"));
	Spin->SetupAttachment(RootComponent);
	Stretcher = Mk(TEXT("Stretcher"), Spin);
	Painting = Mk(TEXT("Painting"), Spin);
	Cork = Mk(TEXT("Cork"), Spin);
	Pinboard = CreateDefaultSubobject<USceneComponent>(TEXT("Pinboard"));
	Pinboard->SetupAttachment(Spin);

	Lamp = CreateDefaultSubobject<USpotLightComponent>(TEXT("Lamp"));
	Lamp->SetupAttachment(RootComponent);
	Lamp->SetIntensityUnits(ELightUnits::Candelas);
	Lamp->SetIntensity(2.4f);
	Lamp->SetAttenuationRadius(360.f);
	Lamp->SetOuterConeAngle(72.f);
	Lamp->SetInnerConeAngle(44.f);
	Lamp->SetLightColor(FLinearColor(1.f, .86f, .66f));
	Lamp->SetCastShadows(true);
	Lamp->SetVolumetricScatteringIntensity(0.f);
	Lamp->LightingChannels.bChannel1 = true;

	View = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
	View->SetupAttachment(RootComponent);
	View->bConstrainAspectRatio = false;

	Pencil = CreateDefaultSubobject<USceneComponent>(TEXT("Pencil"));
	Pencil->SetupAttachment(RootComponent);
}

void ANSQuestBoard::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	Build();
}

void ANSQuestBoard::Build()
{
	const float W = Width, H = Height;
	const float D = CanvasOff;
	const float B = 10.f, Dep = 8.f; // frame moulding width and depth
	UStaticMesh* Cube = NS::Shape(TEXT("Cube"));
	UStaticMesh* Plane = NS::Shape(TEXT("Plane"));
	UStaticMesh* Cyl = NS::Shape(TEXT("Cylinder"));

	// the gold frame stays on the wall; the canvas slides out of it, turns and slides back (the wall shows meanwhile)
	UMaterialInterface* Gold = NS::Flat(this, NS::Hex(TEXT("C99A3E")), 0.3f);
	const float Z = H * 0.5f + B * 0.5f + 0.6f, Y = W * 0.5f + B * 0.5f + 0.6f;
	FrameTop->SetStaticMesh(Cube);
	FrameTop->SetRelativeLocation(FVector(Dep * 0.5f, 0, Z));
	FrameTop->SetRelativeScale3D(FVector(Dep, W + B * 2.f + 1.2f, B) / 100.f);
	FrameBottom->SetStaticMesh(Cube);
	FrameBottom->SetRelativeLocation(FVector(Dep * 0.5f, 0, -Z));
	FrameBottom->SetRelativeScale3D(FVector(Dep, W + B * 2.f + 1.2f, B) / 100.f);
	FrameLeft->SetStaticMesh(Cube);
	FrameLeft->SetRelativeLocation(FVector(Dep * 0.5f, Y, 0));
	FrameLeft->SetRelativeScale3D(FVector(Dep, B, H + 1.2f) / 100.f);
	FrameRight->SetStaticMesh(Cube);
	FrameRight->SetRelativeLocation(FVector(Dep * 0.5f, -Y, 0));
	FrameRight->SetRelativeScale3D(FVector(Dep, B, H + 1.2f) / 100.f);
	for (UStaticMeshComponent* F : { FrameTop.Get(), FrameBottom.Get(), FrameLeft.Get(), FrameRight.Get() })
	{
		F->SetMaterial(0, Gold);
		F->SetCollisionProfileName(TEXT("BlockAll"));
	}

	// the canvas: painting on the front, cork on the back
	PlaceCanvas();
	Stretcher->SetStaticMesh(Cube);
	Stretcher->SetRelativeScale3D(FVector(2.6f, W, H) / 100.f);
	Stretcher->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("4A3020")), 0.8f));
	Stretcher->SetCollisionProfileName(TEXT("BlockAll"));
	Stretcher->SetCanEverAffectNavigation(false);    // it moves (and it's up on the wall)
	Painting->SetStaticMesh(Plane);
	Painting->SetRelativeTransform(FTransform(FacePlusX(), FVector(1.35f, 0, 0), FVector(W / 100.f, H / 100.f, 1.f)));
	UMaterialInterface* Pic = NS::Mat(TEXT("MI_PaintingJanitor"));
	Painting->SetMaterial(0, Pic ? Pic : NS::Flat(this, NS::Hex(TEXT("3E5C8A")), 0.6f));
	NoCollide(Painting);
	Cork->SetStaticMesh(Plane);
	Cork->SetRelativeTransform(FTransform(FaceMinusX(), FVector(-1.35f, 0, 0), FVector(W / 100.f, H / 100.f, 1.f)));
	UMaterialInterface* CorkMat = NS::Mat(TEXT("MI_Cork"));
	Cork->SetMaterial(0, CorkMat ? CorkMat : NS::Flat(this, NS::Hex(TEXT("C48E58")), 0.9f));
	// the canvas casts no shadow: slid out from the wall, the closet lamp would throw it onto the wall behind as a
	// big dark slab (flat on the wall it hardly casts one anyway)
	for (UStaticMeshComponent* C : { Stretcher.Get(), Painting.Get(), Cork.Get() }) C->SetCastShadow(false);
	NoCollide(Cork);
	// cards go on the cork: X out of it, Y the viewer's left, Z up
	Pinboard->SetRelativeLocationAndRotation(FVector(-1.35f, 0, 0), FRotator(0, 180.f, 0));

	// a brass picture lamp over the frame
	UMaterialInterface* Brass = NS::Flat(this, NS::Hex(TEXT("B5862F")), 0.25f);
	LampArm->SetStaticMesh(Cyl);
	LampArm->SetRelativeLocationAndRotation(FVector(10.f, 0, Z + 13.f), FRotator(90.f, 0, 0));
	LampArm->SetRelativeScale3D(FVector(0.022f, 0.022f, 0.2f));
	LampArm->SetMaterial(0, Brass);
	NoCollide(LampArm);
	LampShade->SetStaticMesh(Cyl);
	LampShade->SetRelativeLocationAndRotation(FVector(20.f, 0, Z + 13.f), FRotator(0, 0, 90.f));
	LampShade->SetRelativeScale3D(FVector(0.055f, 0.055f, W * 0.42f / 100.f));
	LampShade->SetMaterial(0, Brass);
	NoCollide(LampShade);
	const FVector LampAt(30.f, 0, Z + 12.f);
	Lamp->SetRelativeLocationAndRotation(LampAt, (FVector(D, 0, -H * 0.12f) - LampAt).Rotation());

	View->SetRelativeLocationAndRotation(FVector(ViewDist, 0, 0), FRotator(0, 180.f, 0));
	View->SetFieldOfView(ViewFov);
}

void ANSQuestBoard::PlaceCanvas()
{
	Spin->SetRelativeLocationAndRotation(FVector(CanvasOff + Pull, 0, 0), FRotator(0, Angle, 0));
}

void ANSQuestBoard::BeginPlay()
{
	Super::BeginPlay();
	Build();
	ViewHome = FVector(ViewDist, 0, 0);
	Renderer = new FWidgetRenderer(false, true);
	// the pencil the janitor scribbles with: tip at the origin, the rest of it up +Z
	if (Pencil->GetNumChildrenComponents() == 0)
	{
		auto P = [this](const TCHAR* N, const TCHAR* Shape, float Z0, float Len, float R, const TCHAR* Col, float Rough, FRotator Rot = FRotator::ZeroRotator) {
			UStaticMeshComponent* C = NS::Part(this, Pencil, N, NS::Shape(Shape), FVector(0, 0, Z0 + Len * 0.5f), Rot, FVector(R / 50.f, R / 50.f, Len / 100.f));
			C->SetMaterial(0, NS::Flat(this, NS::Hex(Col), Rough));
			NoCollide(C);
			C->SetCastShadow(false);
			Keep.Add(C);
		};
		P(TEXT("PencilTip"), TEXT("Cone"), 0.f, 2.4f, 0.42f, TEXT("E8C9A0"), 0.7f, FRotator(180.f, 0, 0));
		P(TEXT("PencilLead"), TEXT("Cone"), 0.f, 0.8f, 0.16f, TEXT("2B2B35"), 0.4f, FRotator(180.f, 0, 0));
		P(TEXT("PencilBody"), TEXT("Cylinder"), 2.4f, 11.5f, 0.42f, TEXT("F5C542"), 0.5f);
		P(TEXT("PencilBand"), TEXT("Cylinder"), 13.9f, 1.1f, 0.44f, TEXT("C8CCD4"), 0.3f);
		P(TEXT("PencilEraser"), TEXT("Cylinder"), 15.f, 1.5f, 0.42f, TEXT("F28BA8"), 0.8f);
	}
	Pencil->SetVisibility(false, true);

	// back from another building: everything that was on the board goes straight back up
	if (UNSQuests* Q = UNSQuests::Get(this))
	{
		TArray<int32> Up;
		for (int32 i = 0; i < Q->Cards.Num(); ++i) if (Q->Cards[i].State == ENSCardState::Pinned) Up.Add(i);
		Up.StableSort([Q](int32 A, int32 B) { return Q->Cards[A].KnownAt < Q->Cards[B].KnownAt; });
		for (int32 Card : Up) { const int32 I = Vis.Add(MakeVis(Card)); Settle(Vis[I]); }
	}
}

void ANSQuestBoard::EndPlay(const EEndPlayReason::Type Why)
{
	if (Renderer)
	{
		BeginCleanup(Renderer);
		Renderer = nullptr;
	}
	Super::EndPlay(Why);
}

// --------------------------------------------------------------------------------------------- interact
FText ANSQuestBoard::GetPrompt(ANSCharacter*) const
{
	const UNSQuests* Q = UNSQuests::Get(this);
	const int32 N = Q ? Q->NumPending() : 0;
	return N > 0 ? FText::Format(NSLOCTEXT("NS", "BoardNew", "Turn the painting around   ·   {0} new to pin up"), N)
	             : NSLOCTEXT("NS", "Board", "Turn the painting around");
}

bool ANSQuestBoard::CanInteract(ANSCharacter*) const
{
	return !bOpen && Flip == EFlip::None;
}

void ANSQuestBoard::Interact(ANSCharacter* By)
{
	if (ANSPlayerController* PC = By ? Cast<ANSPlayerController>(By->GetController()) : nullptr) PC->OpenBoard(this);
}

void ANSQuestBoard::Open(ANSPlayerController* PC)
{
	if (bOpen || !PC) return;
	bOpen = true;
	Viewer = PC;
	Flip = EFlip::Opening;
	FlipT = 0.f;
	Selected = Hovered = INDEX_NONE;
	View->SetRelativeLocation(ViewHome);
	// out of the room while it turns: nothing to bump (or trace) into
	Stretcher->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PC->SetViewTargetWithBlend(this, 0.8f, VTBlend_EaseInOut, 2.f);
	NS::Play(this, TEXT("S_Flip"), GetActorLocation(), 0.8f, 1.f, 1500.f);
	if (UNSQuests* Q = UNSQuests::Get(this)) Q->bBoardOpen = true;
}

void ANSQuestBoard::Close()
{
	if (!bOpen) return;
	SkipAhead();
	bOpen = false;
	Selected = Hovered = INDEX_NONE;
	Flip = EFlip::Closing;
	FlipT = 0.f;
	// the board's camera stays on it while it turns back; it heads home once the painting's in (Tick)
	CloseFrom = View->GetRelativeLocation() - ViewHome;
	NS::Play(this, TEXT("S_Flip"), GetActorLocation(), 0.7f, 0.9f, 1500.f);
	if (UNSQuests* Q = UNSQuests::Get(this)) Q->bBoardOpen = false;
}

bool ANSQuestBoard::IsBusy() const
{
	return Flip != EFlip::None || Add != EAdd::None;
}

FString ANSQuestBoard::Status() const
{
	switch (Add)
	{
	case EAdd::Raise: case EAdd::Write: return TEXT("Writing it down...");
	case EAdd::Fly: case EAdd::Pin: return TEXT("Pinning it up...");
	case EAdd::String: case EAdd::Rest: return TEXT("Connecting the dots...");
	default: return FString();
	}
}

// --------------------------------------------------------------------------------------------- cards
int32 ANSQuestBoard::FindVis(int32 Card) const
{
	return Vis.IndexOfByPredicate([Card](const FVis& V) { return V.Card == Card; });
}

TArray<int32> ANSQuestBoard::PinnedCards() const
{
	TArray<int32> Out;
	for (const FVis& V : Vis) if (V.bPinned) Out.Add(V.Card);
	return Out;
}

FVector2D ANSQuestBoard::AutoPlace(const FVector2D& Size) const
{
	// spiral out from the middle until it doesn't cover anything already up
	for (int32 i = 0; i < 400; ++i)
	{
		const float A = i * 0.62f, R = i * 0.9f;
		const FVector2D P(FMath::Cos(A) * R * 1.3f, FMath::Sin(A) * R);
		if (FMath::Abs(P.X) > Width * 0.5f - Size.X * 0.5f - 4.f || FMath::Abs(P.Y) > Height * 0.5f - Size.Y * 0.5f - 4.f) continue;
		bool bFree = true;
		for (const FVis& V : Vis)
		{
			if (FMath::Abs(V.At.X - P.X) < (V.Size.X + Size.X) * 0.5f + 2.f && FMath::Abs(V.At.Y - P.Y) < (V.Size.Y + Size.Y) * 0.5f + 2.f) { bFree = false; break; }
		}
		if (bFree) return P;
	}
	return FVector2D(FMath::FRandRange(-40.f, 40.f), FMath::FRandRange(-25.f, 25.f));
}

ANSQuestBoard::FVis ANSQuestBoard::MakeVis(int32 Card)
{
	UNSQuests* Q = UNSQuests::Get(this);
	FVis V;
	V.Card = Card;
	if (!Q || !Q->Cards.IsValidIndex(Card)) return V;
	const FNSCard& C = Q->Cards[Card];
	if (C.bPhoto) { V.Size = FVector2D(18.f, 21.6f); V.Px = FIntPoint(360, 432); V.bPhoto = true; }
	V.At = C.bHasAt ? C.At : AutoPlace(V.Size);
	V.Tilt = C.Tilt;
	V.Depth = 0.12f + 0.04f * Vis.Num();
	V.RT = FWidgetRenderer::CreateTargetFor(FVector2D(V.Px.X, V.Px.Y), TF_Bilinear, false);
	if (V.RT) Keep.Add(V.RT);
	UMaterialInterface* Base = NS::Mat(TEXT("M_Image"));
	UMaterialInstanceDynamic* M = Base ? UMaterialInstanceDynamic::Create(Base, this) : nullptr;
	if (M)
	{
		M->SetTextureParameterValue(TEXT("Tex"), V.RT);
		M->SetScalarParameterValue(TEXT("Glow"), 0.1f);
		M->SetScalarParameterValue(TEXT("Roughness"), 0.9f);
		Keep.Add(M);
	}
	V.Mat = M;
	const FString N = FString::Printf(TEXT("Card_%s"), *C.Id);
	V.Face = NS::Part(this, Pinboard, FName(*(N + TEXT("_Face"))), NS::Shape(TEXT("Plane")));
	V.Face->SetMaterial(0, M);
	NoCollide(V.Face);
	V.Face->SetWorldTransform(HeldXf(V));
	LightHeld(V, 1.f);
	V.PinHead = NS::Part(this, Pinboard, FName(*(N + TEXT("_Pin"))), NS::Shape(TEXT("Sphere")), PinPoint(V), FRotator::ZeroRotator, FVector(0.024f));
	V.PinHead->SetMaterial(0, NS::Flat(this, NS::Hex(C.bPhoto ? TEXT("F2B53A") : TEXT("E0413F")), 0.22f));
	NoCollide(V.PinHead);
	V.PinHead->SetVisibility(false);
	Keep.Add(V.Face);
	Keep.Add(V.PinHead);
	return V;
}

void ANSQuestBoard::Draw(FVis& V, int32 Chars)
{
	UNSQuests* Q = UNSQuests::Get(this);
	if (!Renderer || !V.RT || !Q || !Q->Cards.IsValidIndex(V.Card)) return;
	const FNSCard& C = Q->Cards[V.Card];
	if (Chars == V.Written && C.bPassed == V.bPassedShown) return;
	V.Written = Chars;
	V.bPassedShown = C.bPassed;
	const FString T = C.Text.Left(Chars);
	TSharedRef<SWidget> W = C.bPhoto ? NSUI::PrintCard(UNSStory::Get(this), C.Photo, T, C.Ink, C.bPassed) : NSUI::NoteCard(T, C.Paper, C.Ink, C.bPassed);
	Renderer->DrawWidget(V.RT, W, FVector2D(V.Px.X, V.Px.Y), 0.f, false);
}

FTransform ANSQuestBoard::BoardXf(const FVis& V) const
{
	const FQuat Q = FQuat(FVector::ForwardVector, FMath::DegreesToRadians(V.Tilt)) * FacePlusX();
	const float Pop = 1.f + 0.06f * V.Lift;
	const FTransform Local(Q, FVector(V.Depth + V.Lift * 0.9f, -V.At.X, V.At.Y), FVector(V.Size.X / 100.f, V.Size.Y / 100.f, 1.f) * Pop);
	return Local * Pinboard->GetComponentTransform();
}

FVector ANSQuestBoard::PinPoint(const FVis& V) const
{
	const FQuat Q = FQuat(FVector::ForwardVector, FMath::DegreesToRadians(V.Tilt)) * FacePlusX();
	const FTransform Local(Q, FVector(V.Depth, -V.At.X, V.At.Y), FVector(V.Size.X / 100.f, V.Size.Y / 100.f, 1.f));
	// a little under the middle of the top edge (the plane's V runs down, so the top is -50)
	return Local.TransformPosition(FVector(0, -50.f + (V.bPhoto ? 1.15f : 1.5f) * 100.f / V.Size.Y, 0)) + FVector(0.9f, 0, 0);
}

FTransform ANSQuestBoard::HeldXf(const FVis& V) const
{
	const FTransform Cam = View->GetComponentTransform();
	const FVector F = Cam.GetUnitAxis(EAxis::X), R = Cam.GetUnitAxis(EAxis::Y), U = Cam.GetUnitAxis(EAxis::Z);
	const FQuat Q = FQuat(-F, FMath::DegreesToRadians(-3.f)) * FMatrix(R, -U, -F, FVector::ZeroVector).ToQuat();
	// far enough that it fills about 60% of the screen's height (16:9)
	const float TanHalfV = FMath::Tan(FMath::DegreesToRadians(View->FieldOfView * 0.5f)) * 9.f / 16.f;
	const float Dist = V.Size.Y / (2.f * TanHalfV) / 0.6f;
	return FTransform(Q, Cam.GetLocation() + F * Dist - U * 1.5f, FVector(V.Size.X / 100.f, V.Size.Y / 100.f, 1.f));
}

void ANSQuestBoard::LightHeld(FVis& V, float Held)
{
	// held up in front of you it's right under the closet's ceiling lamp, which blows the paper out: in your hands it
	// takes no direct light and shows its own colours instead; on the board the picture lamp lights it
	if (!V.Face) return;
	V.Face->SetLightingChannels(Held < 0.5f, Held >= 0.5f, false);
	if (V.Mat) V.Mat->SetScalarParameterValue(TEXT("Glow"), FMath::Lerp(0.1f, 0.72f, FMath::Clamp(Held, 0.f, 1.f)));
}

float ANSQuestBoard::WriteSecs(const FVis& V) const
{
	const UNSQuests* Q = UNSQuests::Get(this);
	const int32 Len = Q && Q->Cards.IsValidIndex(V.Card) ? Q->Cards[V.Card].Text.Len() : 8;
	return FMath::Clamp(0.4f + Len * 0.065f, 0.9f, 3.4f);
}

void ANSQuestBoard::PlacePencil(const FVis& V, float U)
{
	const UNSQuests* Q = UNSQuests::Get(this);
	if (!Q || !Q->Cards.IsValidIndex(V.Card) || !V.Face) return;
	const FNSCard& C = Q->Cards[V.Card];
	// roughly where the words are landing on the card (0..1 across, 0..1 down)
	const int32 Len = FMath::Max(1, C.Text.Len());
	const float PerLine = C.bPhoto ? 20.f : 15.f;
	const int32 Lines = FMath::Max(1, FMath::CeilToInt(Len / PerLine));
	const float Pos = FMath::Min(U * Lines, Lines - 0.001f);
	const int32 Line = FMath::FloorToInt(Pos);
	const float Frac = Pos - Line;
	const float Fill = Line < Lines - 1 ? 1.f : (Len - PerLine * (Lines - 1)) / PerLine;
	float X, Y;
	if (C.bPhoto)
	{
		const float Half = 0.42f * FMath::Clamp(Fill, 0.15f, 1.f);
		X = 0.5f - Half + 2.f * Half * Frac;
		Y = 0.86f;
	}
	else
	{
		X = 0.16f + 0.76f * Fill * Frac;
		Y = 0.32f + Line * 0.145f;
	}
	const float T = GetWorld()->GetTimeSeconds();
	X += FMath::Sin(T * 37.f) * 0.008f;
	Y += FMath::Sin(T * 23.f) * 0.012f - 0.02f * FMath::Abs(FMath::Sin(T * 11.f));
	const FTransform Xf = V.Face->GetComponentTransform();
	const FVector Tip = Xf.TransformPosition(FVector((X - 0.5f) * 100.f, (Y - 0.5f) * 100.f, 0.f)) + Xf.GetUnitAxis(EAxis::Z) * 0.2f;
	const FTransform Cam = View->GetComponentTransform();
	const FVector Dir = (-Cam.GetUnitAxis(EAxis::X) * 0.55f + Cam.GetUnitAxis(EAxis::Y) * 0.5f - Cam.GetUnitAxis(EAxis::Z) * 0.65f).GetSafeNormal();
	Pencil->SetWorldLocationAndRotation(Tip, FRotationMatrix::MakeFromZ(Dir).Rotator());
}

// --------------------------------------------------------------------------------------------- pinning
void ANSQuestBoard::StartNext()
{
	UNSQuests* Q = UNSQuests::Get(this);
	const TArray<int32> P = Q ? Q->Pending() : TArray<int32>();
	if (P.Num() == 0)
	{
		Add = EAdd::None;
		Pencil->SetVisibility(false, true);
		return;
	}
	Selected = Hovered = INDEX_NONE;
	AddVis = Vis.Add(MakeVis(P[0]));
	Draw(Vis[AddVis], 0);
	Add = EAdd::Raise;
	AddT = 0.f;
	NS::Play2D(this, TEXT("S_Pickup"), 0.3f, 1.5f);
}

void ANSQuestBoard::Settle(FVis& V)
{
	UNSQuests* Q = UNSQuests::Get(this);
	if (!Q || !Q->Cards.IsValidIndex(V.Card)) return;
	Draw(V, Q->Cards[V.Card].Text.Len());
	V.Face->SetWorldTransform(BoardXf(V));
	LightHeld(V, 0.f);
	V.PinHead->SetRelativeLocation(PinPoint(V));
	V.PinHead->SetRelativeScale3D(FVector(0.024f));
	V.PinHead->SetVisibility(true);
	V.bPinned = true;
	Q->Pin(V.Card);
	AddStrings(V.Card, true);
}

void ANSQuestBoard::SkipAhead()
{
	UNSQuests* Q = UNSQuests::Get(this);
	if (Flip == EFlip::Opening)
	{
		Flip = EFlip::None;
		Angle = 180.f;
		Pull = 0.f;
		PlaceCanvas();
	}
	if (Add != EAdd::None && Vis.IsValidIndex(AddVis) && !Vis[AddVis].bPinned) Settle(Vis[AddVis]);
	// and anything else waiting (pinning can bring more to mind, so keep going until there's nothing left)
	for (int32 Guard = 0; Q && Guard < 64; ++Guard)
	{
		const TArray<int32> P = Q->Pending();
		if (P.Num() == 0) break;
		const int32 I = Vis.Add(MakeVis(P[0]));
		Settle(Vis[I]);
	}
	for (FStringVis& S : Strings) { S.Grow = 1.f; LayString(S); }
	Add = EAdd::None;
	Pencil->SetVisibility(false, true);
}

void ANSQuestBoard::AddStrings(int32 Card, bool bInstant)
{
	UNSQuests* Q = UNSQuests::Get(this);
	if (!Q || !Q->Cards.IsValidIndex(Card)) return;
	UMaterialInterface* Red = NS::Flat(this, NS::Hex(TEXT("D7263D")), 0.55f, 0.12f);
	int32 Added = 0;
	auto One = [&](int32 A, int32 B) {
		if (A == B || !Q->Cards.IsValidIndex(A) || !Q->Cards.IsValidIndex(B)) return;
		if (Strings.ContainsByPredicate([&](const FStringVis& S) { return (S.A == A && S.B == B) || (S.A == B && S.B == A); })) return;
		const int32 VA = FindVis(A), VB = FindVis(B);
		if (!Vis.IsValidIndex(VA) || !Vis.IsValidIndex(VB) || !Vis[VA].bPinned || !Vis[VB].bPinned) return;
		FStringVis S;
		S.A = A;
		S.B = B;
		// it sags a little between the pins
		const FVector PA = PinPoint(Vis[VA]), PB = PinPoint(Vis[VB]);
		const float Sag = FMath::Clamp(FVector::Dist(PA, PB) * 0.07f, 0.8f, 7.f);
		const int32 N = 12;
		for (int32 i = 0; i <= N; ++i)
		{
			const float T = (float)i / N;
			FVector P = FMath::Lerp(PA, PB, T);
			P.Z -= Sag * 4.f * T * (1.f - T);
			P.X = FMath::Max(PA.X, PB.X) + 0.1f;
			S.Pts.Add(P);
		}
		for (int32 i = 0; i < N; ++i)
		{
			UStaticMeshComponent* Seg = NS::Part(this, Pinboard, FName(*FString::Printf(TEXT("String_%d_%d_%d"), A, B, i)), NS::Shape(TEXT("Cylinder")));
			Seg->SetMaterial(0, Red);
			NoCollide(Seg);
			Seg->SetVisibility(false);
			S.Segs.Add(Seg);
			Keep.Add(Seg);
		}
		S.Grow = bInstant ? 1.f : 0.f;
		LayString(S);
		Strings.Add(S);
		++Added;
	};
	const FNSCard& C = Q->Cards[Card];
	for (const FString& L : C.Links) One(Card, Q->FindCard(L));
	for (const FVis& V : Vis)
	{
		if (V.bPinned && Q->Cards.IsValidIndex(V.Card) && Q->Cards[V.Card].Links.Contains(C.Id)) One(V.Card, Card);
	}
	if (Added > 0 && !bInstant) NS::Play2D(this, TEXT("S_Scribble"), 0.25f, 0.6f);
}

void ANSQuestBoard::LayString(FStringVis& S)
{
	const int32 N = S.Segs.Num();
	const float Shown = S.Grow * N;
	for (int32 i = 0; i < N; ++i)
	{
		const float Part = FMath::Clamp(Shown - i, 0.f, 1.f);
		if (Part <= 0.f) { S.Segs[i]->SetVisibility(false); continue; }
		const FVector A = S.Pts[i], B = FMath::Lerp(S.Pts[i], S.Pts[i + 1], Part);
		const FVector D = B - A;
		const float L = D.Size();
		if (L < 0.01f) { S.Segs[i]->SetVisibility(false); continue; }
		S.Segs[i]->SetVisibility(true);
		S.Segs[i]->SetRelativeLocationAndRotation((A + B) * 0.5f, FRotationMatrix::MakeFromZ(D / L).Rotator());
		S.Segs[i]->SetRelativeScale3D(FVector(0.0034f, 0.0034f, (L + 0.12f) / 100.f));
	}
}

// --------------------------------------------------------------------------------------------- looking around
bool ANSQuestBoard::RayToBoard(const FVector2D& Pixel, FVector& Hit) const
{
	ANSPlayerController* PC = Viewer.Get();
	FVector O, D;
	if (!PC || !PC->DeprojectScreenPositionToWorld((float)Pixel.X, (float)Pixel.Y, O, D)) return false;
	const FVector N = Pinboard->GetForwardVector();
	const float Den = FVector::DotProduct(D, N);
	if (FMath::Abs(Den) < 1e-4f) return false;
	const float T = FVector::DotProduct(Pinboard->GetComponentLocation() - O, N) / Den;
	if (T < 0.f) return false;
	Hit = O + D * T;
	return true;
}

int32 ANSQuestBoard::CardAt(const FVector& Hit) const
{
	for (int32 i = Vis.Num() - 1; i >= 0; --i)      // the last one up is on top
	{
		const FVis& V = Vis[i];
		if (!V.bPinned || !V.Face) continue;
		const FVector L = V.Face->GetComponentTransform().InverseTransformPosition(Hit);
		if (FMath::Abs(L.X) <= 53.f && FMath::Abs(L.Y) <= 53.f) return V.Card;
	}
	return INDEX_NONE;
}

void ANSQuestBoard::HoverAt(const FVector2D& Pixel)
{
	FVector Hit;
	Hovered = (!IsBusy() && RayToBoard(Pixel, Hit)) ? CardAt(Hit) : INDEX_NONE;
}

void ANSQuestBoard::ClickAt(const FVector2D& Pixel)
{
	if (IsBusy()) return;
	HoverAt(Pixel);
	Select(Hovered == Selected ? INDEX_NONE : Hovered);
}

void ANSQuestBoard::Select(int32 Card)
{
	if (Card == Selected) return;
	Selected = Card;
	if (Card != INDEX_NONE) NS::Play2D(this, TEXT("S_Pickup"), 0.2f, 1.7f);
}

void ANSQuestBoard::Cycle(int32 Dir)
{
	if (IsBusy()) return;
	const TArray<int32> P = PinnedCards();
	if (P.Num() == 0) return;
	int32 I = P.IndexOfByKey(Selected);
	I = I == INDEX_NONE ? (Dir > 0 ? 0 : P.Num() - 1) : (I + Dir + P.Num()) % P.Num();
	Select(P[I]);
}

// --------------------------------------------------------------------------------------------- tick
void ANSQuestBoard::Tick(float Dt)
{
	Super::Tick(Dt);

	// the canvas slides straight out of the frame, turns round clear of the wall (opening: a little overshoot that
	// settles) and slides back in; the camera backs off with it so it stays framed
	const float P = PullDist();
	if (Flip == EFlip::Opening)
	{
		FlipT += Dt;
		Pull = P * NS::Smooth(FlipT / 0.35f) * (1.f - NS::Smooth((FlipT - 1.f) / 0.35f));
		Angle = 180.f * NS::Back((FlipT - 0.3f) / 0.75f);
		if (FlipT >= 1.35f)
		{
			Flip = EFlip::None;
			Angle = 180.f;
			Pull = 0.f;
			NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.25f, 1.7f, 900.f);
			StartNext();
		}
		View->SetRelativeLocation(ViewHome + FVector(Pull, 0, 0));
	}
	else if (Flip == EFlip::Closing)
	{
		FlipT += Dt;
		Pull = P * NS::Smooth(FlipT / 0.3f) * (1.f - NS::Smooth((FlipT - 0.85f) / 0.3f));
		Angle = 180.f * (1.f - NS::Smooth((FlipT - 0.25f) / 0.6f));
		View->SetRelativeLocation(ViewHome + FVector(Pull, 0, 0) + CloseFrom * (1.f - NS::Smooth(FlipT / 0.3f)));
		if (FlipT >= CloseSecs)
		{
			Flip = EFlip::None;
			Angle = 0.f;
			Pull = 0.f;
			NS::Play(this, TEXT("S_Clank"), GetActorLocation(), 0.25f, 1.5f, 900.f);
			Stretcher->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			// the painting's back in: now the camera goes home (the player gets control back after, NSPlayerController)
			if (Viewer.IsValid() && Viewer->GetPawn()) Viewer->SetViewTargetWithBlend(Viewer->GetPawn(), HomeBlend, VTBlend_EaseInOut, 2.f);
		}
	}
	PlaceCanvas();
	if (!bOpen && Flip == EFlip::None) return;

	// writing up the next thing and pinning it
	UNSQuests* Q = UNSQuests::Get(this);
	if (Add != EAdd::None && Vis.IsValidIndex(AddVis) && Q)
	{
		FVis& V = Vis[AddVis];
		AddT += Dt;
		switch (Add)
		{
		case EAdd::Raise:
		{
			// up from your pocket into view
			const float U = 1.f - FMath::Pow(1.f - FMath::Min(1.f, AddT / 0.35f), 3.f);
			FTransform X = HeldXf(V);
			X.SetLocation(FMath::Lerp(X.GetLocation() - View->GetUpVector() * V.Size.Y * 1.8f, X.GetLocation(), U));
			V.Face->SetWorldTransform(X);
			if (AddT >= 0.35f) { Add = EAdd::Write; AddT = 0.f; ScribbleT = 0.f; }
			break;
		}
		case EAdd::Write:
		{
			V.Face->SetWorldTransform(HeldXf(V));
			const float Secs = WriteSecs(V);
			const float U = FMath::Min(1.f, AddT / Secs);
			Draw(V, FMath::CeilToInt(U * Q->Cards[V.Card].Text.Len()));
			Pencil->SetVisibility(U < 1.f, true);
			if (U < 1.f) PlacePencil(V, U);
			ScribbleT -= Dt;
			if (ScribbleT <= 0.f && U < 1.f) { NS::Play2D(this, TEXT("S_Scribble"), 0.55f, FMath::FRandRange(0.95f, 1.1f)); ScribbleT = 1.05f; }
			if (AddT >= Secs + 0.4f)
			{
				Add = EAdd::Fly;
				AddT = 0.f;
				FlyFrom = V.Face->GetComponentTransform();
				Pencil->SetVisibility(false, true);
			}
			break;
		}
		case EAdd::Fly:
		{
			const float U = NS::Smooth(FMath::Min(1.f, AddT / 0.6f));
			const FTransform To = BoardXf(V);
			FTransform X;
			X.Blend(FlyFrom, To, U);
			X.AddToTranslation(View->GetUpVector() * 7.f * FMath::Sin(U * PI));
			V.Face->SetWorldTransform(X);
			LightHeld(V, U < 0.97f ? 1.f - U * 0.85f : 0.f);
			if (AddT >= 0.6f)
			{
				V.Face->SetWorldTransform(To);
				LightHeld(V, 0.f);
				V.bPinned = true;
				V.PinHead->SetVisibility(true);
				NS::Play2D(this, TEXT("S_Pin"), 0.8f, FMath::FRandRange(0.95f, 1.05f));
				Q->Pin(V.Card);
				Add = EAdd::Pin;
				AddT = 0.f;
			}
			break;
		}
		case EAdd::Pin:
		{
			// the pin comes in from in front and pushes home
			const float U = FMath::Min(1.f, AddT / 0.2f);
			V.PinHead->SetRelativeLocation(PinPoint(V) + FVector(6.f * (1.f - U), 0, 0));
			V.PinHead->SetRelativeScale3D(FVector(0.024f * (1.f + 0.4f * FMath::Sin(U * PI))));
			if (AddT >= 0.25f)
			{
				V.PinHead->SetRelativeLocation(PinPoint(V));
				V.PinHead->SetRelativeScale3D(FVector(0.024f));
				AddStrings(V.Card, false);
				Add = EAdd::String;
				AddT = 0.f;
			}
			break;
		}
		case EAdd::String:
			if (AddT >= 0.5f) { Add = EAdd::Rest; AddT = 0.f; }
			break;
		case EAdd::Rest:
			if (AddT >= 0.35f)
			{
				const int32 Last = V.Card;
				StartNext();
				if (Add == EAdd::None) Select(Last);     // all done: look at the last thing you put up
			}
			break;
		default: break;
		}
	}

	// red string runs out from the pin
	for (FStringVis& S : Strings)
	{
		if (S.Grow >= 1.f) continue;
		S.Grow = FMath::Min(1.f, S.Grow + Dt / 0.45f);
		LayString(S);
	}

	// cards you've passed down the grate since you last looked get their stamp
	if (Q && bOpen)
	{
		for (FVis& V : Vis)
		{
			if (V.bPinned && Q->Cards.IsValidIndex(V.Card) && Q->Cards[V.Card].bPassed != V.bPassedShown) Draw(V, Q->Cards[V.Card].Text.Len());
		}
	}

	// what you're pointing at lifts off the board a touch
	for (FVis& V : Vis)
	{
		if (!V.bPinned || !V.Face) continue;
		const float Want = (V.Card == Hovered || V.Card == Selected) ? 1.f : 0.f;
		if (FMath::IsNearlyEqual(V.Lift, Want, 0.002f)) continue;
		V.Lift = FMath::FInterpTo(V.Lift, Want, Dt, 14.f);
		V.Face->SetWorldTransform(BoardXf(V));
	}

	// the camera leans in on whatever you picked
	if (Flip != EFlip::None) return;
	FVector Want = ViewHome;
	const int32 SV = FindVis(Selected);
	if (bOpen && Flip == EFlip::None && Add == EAdd::None && Vis.IsValidIndex(SV) && Vis[SV].bPinned)
	{
		const FVector At = BoardXf(Vis[SV]).GetLocation() + Pinboard->GetForwardVector() * 46.f;
		Want = GetActorTransform().InverseTransformPosition(At);
	}
	View->SetRelativeLocation(FMath::VInterpTo(View->GetRelativeLocation(), Want, Dt, 5.f));
}
