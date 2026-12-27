#include "NSMachine.h"
#include "NSAssets.h"
#include "NSPlant.h"
#include "NightShift.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/AudioComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Materials/MaterialInstanceDynamic.h"

// ============================================================================================ reading the files
namespace
{
	TMap<FString, TSharedPtr<FJsonObject>> GFiles;

	TSharedPtr<FJsonObject> Def(const FString& Kind)
	{
		FString File, Name;
		if (!Kind.Split(TEXT("/"), &File, &Name)) { UE_LOG(LogNightShift, Warning, TEXT("machine: kind '%s' isn't file/kind"), *Kind); return nullptr; }
		TSharedPtr<FJsonObject>* Hit = GFiles.Find(File);
		if (!Hit)
		{
			const FString Path = FPaths::ProjectDir() / TEXT("Data/machines") / (File + TEXT(".json"));
			FString Text;
			TSharedPtr<FJsonObject> Root;
			if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
			{
				UE_LOG(LogNightShift, Warning, TEXT("machine: can't read %s"), *Path);
				Root = MakeShared<FJsonObject>();
			}
			Hit = &GFiles.Add(File, Root);
		}
		const TSharedPtr<FJsonObject>* D = nullptr;
		if ((*Hit)->TryGetObjectField(Name, D) && D) return *D;
		UE_LOG(LogNightShift, Warning, TEXT("machine: no '%s' in Data/machines/%s.json"), *Name, *File);
		return nullptr;
	}

	double Num(const TSharedPtr<FJsonObject>& O, const TCHAR* K, double D)
	{
		double V;
		return O.IsValid() && O->TryGetNumberField(K, V) ? V : D;
	}

	FString Str(const TSharedPtr<FJsonObject>& O, const TCHAR* K, const FString& D = FString())
	{
		FString V;
		return O.IsValid() && O->TryGetStringField(K, V) ? V : D;
	}

	bool Bool(const TSharedPtr<FJsonObject>& O, const TCHAR* K, bool D)
	{
		bool V;
		return O.IsValid() && O->TryGetBoolField(K, V) ? V : D;
	}

	TSharedPtr<FJsonObject> Obj(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
	{
		const TSharedPtr<FJsonObject>* V = nullptr;
		return O.IsValid() && O->TryGetObjectField(K, V) && V ? *V : nullptr;
	}

	TArray<TSharedPtr<FJsonValue>> Arr(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
	{
		const TArray<TSharedPtr<FJsonValue>>* V = nullptr;
		return O.IsValid() && O->TryGetArrayField(K, V) && V ? *V : TArray<TSharedPtr<FJsonValue>>();
	}

	FVector ToVec(const TArray<TSharedPtr<FJsonValue>>& A, const FVector& D)
	{
		if (A.Num() == 1) return FVector(A[0]->AsNumber());
		if (A.Num() < 3) return D;
		return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber());
	}

	/** [x, y, z] (or a single number for all three) */
	FVector Vec(const TSharedPtr<FJsonObject>& O, const TCHAR* K, const FVector& D)
	{
		if (!O.IsValid()) return D;
		double N;
		if (O->TryGetNumberField(K, N)) return FVector(N);
		return ToVec(Arr(O, K), D);
	}

	/** [pitch, yaw, roll] */
	FRotator Rot(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
	{
		const FVector V = Vec(O, K, FVector::ZeroVector);
		return FRotator(V.X, V.Y, V.Z);
	}

	float Frac(float X) { return X - FMath::FloorToFloat(X); }

	/** How far through the window [From, To] of the cycle P is (0..1), or -1 outside it. Windows may wrap (To < From). */
	float WindowU(float P, float From, float To)
	{
		float Len = To - From;
		if (Len <= 0.f) Len += 1.f;
		const float D = Frac(P - From);
		return D <= Len ? D / FMath::Max(Len, 1e-4f) : -1.f;
	}

	float Hash01(int32 N, float Seed)
	{
		uint32 H = uint32(N) * 2654435761u ^ uint32(Seed * 7919.f + 17.f);
		H ^= H >> 15; H *= 2246822519u; H ^= H >> 13; H *= 3266489917u; H ^= H >> 16;
		return float(H & 0xFFFFFF) / float(0xFFFFFF);
	}

	FVector CameraAt(const UWorld* W)
	{
		const APlayerController* PC = W ? W->GetFirstPlayerController() : nullptr;
		if (PC && PC->PlayerCameraManager) return PC->PlayerCameraManager->GetCameraLocation();
		if (PC && PC->GetPawn()) return PC->GetPawn()->GetActorLocation();
		return FVector(FLT_MAX);
	}
}

// ============================================================================================ timing
float ANSMachine::FTiming::Eval(float P, float Time) const
{
	if (Prof == EProf::Sine)
	{
		const float Ph = Hz > 0.f ? Time * Hz : P;
		return FMath::Sin(2.f * PI * (Ph + Shift));
	}
	const float U = bWindow ? WindowU(Frac(P - Shift), From, To) : Frac(P - Shift);
	if (U < 0.f) return 0.f;
	switch (Prof)
	{
	case EProf::Saw: return U;
	case EProf::Step: return 1.f;
	case EProf::Hold: return FMath::Clamp(FMath::Min(U, 1.f - U) / 0.06f, 0.f, 1.f);
	case EProf::Bounce: return U < 0.15f ? NS::Smooth(U / 0.15f) : 1.f - NS::Smooth((U - 0.15f) / 0.85f);
	default:
		if (U < EaseIn) return NS::Smooth(U / FMath::Max(EaseIn, 1e-3f));
		if (U > 1.f - EaseOut) return 1.f - NS::Smooth((U - (1.f - EaseOut)) / FMath::Max(EaseOut, 1e-3f));
		return 1.f;
	}
}

float ANSMachine::FTiming::Gate(float P) const
{
	if (!bWindow) return 1.f;
	const float U = WindowU(Frac(P - Shift), From, To);
	if (U < 0.f) return 0.f;
	if (Prof == EProf::Step) return 1.f;
	if (U < EaseIn) return NS::Smooth(U / FMath::Max(EaseIn, 1e-3f));
	if (U > 1.f - EaseOut) return 1.f - NS::Smooth((U - (1.f - EaseOut)) / FMath::Max(EaseOut, 1e-3f));
	return 1.f;
}

ANSMachine::FTiming ANSMachine::ReadTiming(const TSharedPtr<FJsonObject>& O, EProf Default) const
{
	FTiming T;
	T.Prof = Default;
	const FString P = Str(O, TEXT("profile")).ToLower();
	if (P == TEXT("saw")) T.Prof = EProf::Saw;
	else if (P == TEXT("hold")) T.Prof = EProf::Hold;
	else if (P == TEXT("bounce")) T.Prof = EProf::Bounce;
	else if (P == TEXT("sine")) T.Prof = EProf::Sine;
	else if (P == TEXT("step")) T.Prof = EProf::Step;
	else if (P == TEXT("press")) T.Prof = EProf::Press;
	T.Hz = Num(O, TEXT("hz"), 0.0);
	if (T.Hz > 0.f && P.IsEmpty()) T.Prof = EProf::Sine;
	const TArray<TSharedPtr<FJsonValue>> W = Arr(O, TEXT("window"));
	if (W.Num() >= 2) { T.bWindow = true; T.From = W[0]->AsNumber(); T.To = W[1]->AsNumber(); }
	const TArray<TSharedPtr<FJsonValue>> E = Arr(O, TEXT("ease"));
	if (E.Num() >= 2) { T.EaseIn = E[0]->AsNumber(); T.EaseOut = E[1]->AsNumber(); }
	else if (O.IsValid() && O->HasField(TEXT("ease"))) T.EaseIn = T.EaseOut = Num(O, TEXT("ease"), 0.3);
	T.Shift = Num(O, TEXT("shift"), 0.0);
	return T;
}

// ============================================================================================ the machine
ANSMachine::ANSMachine()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ANSMachine::BeginPlay()
{
	Super::BeginPlay();
	Build();
}

float ANSMachine::CyclePhase() const
{
	return Frac((Clock + PhaseOffset) / FMath::Max(Period, 0.05f));
}

UMaterialInterface* ANSMachine::FlatMat(const FString& Hex, float Rough, float Glow)
{
	const FString Key = FString::Printf(TEXT("%s_%.2f_%.2f"), *Hex, Rough, Glow);
	if (TObjectPtr<UMaterialInterface>* Hit = MatCache.Find(Key)) return Hit->Get();
	UMaterialInterface* M = NS::Flat(this, NS::Hex(*Hex.Replace(TEXT("#"), TEXT(""))), Rough, Glow);
	MatCache.Add(Key, M);
	return M;
}

UStaticMesh* ANSMachine::MeshOf(const TSharedPtr<FJsonObject>& O, FVector& ShapeScale) const
{
	ShapeScale = FVector::OneVector;
	const FString M = Str(O, TEXT("mesh"));
	if (!M.IsEmpty()) return NS::Mesh(*M);
	const FString S = Str(O, TEXT("shape"));
	if (S.IsEmpty()) return nullptr;
	// engine shapes are 100 cm across: "size" is in cm
	ShapeScale = Vec(O, TEXT("size"), FVector(100.f)) / 100.f;
	return NS::Shape(*S);
}

void ANSMachine::Clear()
{
	for (UObject* O : Made)
		if (UActorComponent* C = Cast<UActorComponent>(O)) C->DestroyComponent();
	Made.Reset();
	Parts.Reset(); Flows.Reset(); Fx.Reset(); Sounds.Reset(); Lights.Reset();
	bBuilt = false;
}

void ANSMachine::Build()
{
	Clear();
	const TSharedPtr<FJsonObject> D = Def(Kind);
	if (!D.IsValid()) return;
	Period = Num(D, TEXT("period"), 4.0);
	TMap<FString, USceneComponent*> Ids;
	for (const TSharedPtr<FJsonValue>& V : Arr(D, TEXT("parts"))) ReadPart(V->AsObject(), Ids);
	for (const TSharedPtr<FJsonValue>& V : Arr(D, TEXT("flows"))) ReadFlow(V->AsObject());
	for (const TSharedPtr<FJsonValue>& V : Arr(D, TEXT("fx"))) ReadFx(V->AsObject());
	for (const TSharedPtr<FJsonValue>& V : Arr(D, TEXT("sounds"))) ReadSound(V->AsObject());
	for (const TSharedPtr<FJsonValue>& V : Arr(D, TEXT("lights"))) ReadLight(V->AsObject(), Ids);
	bBuilt = true;
	bActive = true;
	PrevPhase = CyclePhase();
	// pose everything once, so a machine out of range still stands there assembled
	TickParts(0.f, PrevPhase);
	TickFlows(0.f, PrevPhase);
}

void ANSMachine::ReadPart(const TSharedPtr<FJsonObject>& O, TMap<FString, USceneComponent*>& Ids)
{
	if (!O.IsValid()) return;
	FVector ShapeScale;
	UStaticMesh* M = MeshOf(O, ShapeScale);
	const bool bPivot = Bool(O, TEXT("pivot"), false);
	if (!M && !bPivot) { UE_LOG(LogNightShift, Warning, TEXT("machine %s: a part with no mesh (%s)"), *Kind, *Str(O, TEXT("mesh"), Str(O, TEXT("shape")))); return; }
	const TSharedPtr<FJsonObject> Rep = Obj(O, TEXT("repeat"));
	const int32 Count = FMath::Max(1, int32(Num(Rep, TEXT("count"), 1.0)));
	const FVector Step = Vec(Rep, TEXT("step"), FVector::ZeroVector);
	const FRotator RotStep = Rot(Rep, TEXT("rot"));
	const float Delay = Num(Rep, TEXT("delay"), 0.0);
	const FVector MoveStep = Vec(Rep, TEXT("move"), FVector::ZeroVector);      // each copy moves this much further
	USceneComponent* Parent = RootComponent;
	const FString ParentId = Str(O, TEXT("parent"));
	if (!ParentId.IsEmpty())
	{
		if (USceneComponent** P = Ids.Find(ParentId)) Parent = *P;
		else UE_LOG(LogNightShift, Warning, TEXT("machine %s: no part '%s' to attach to (parents go first)"), *Kind, *ParentId);
	}
	const FVector At = Vec(O, TEXT("at"), FVector::ZeroVector);
	const FRotator R0 = Rot(O, TEXT("rot"));
	const FVector Sc = Vec(O, TEXT("scale"), FVector::OneVector) * ShapeScale;
	const FString Col = Str(O, TEXT("color"));
	const float Rough = Num(O, TEXT("rough"), 0.6), Glow = Num(O, TEXT("glow"), 0.0);
	const bool bCollide = Bool(O, TEXT("collide"), false), bShadow = Bool(O, TEXT("shadow"), true);
	const FString Lens = Str(O, TEXT("lens"));
	const float PartDelay = Num(O, TEXT("delay"), 0.0);
	for (int32 i = 0; i < Count; ++i)
	{
		FPart Pt;
		USceneComponent* C;
		if (M)
		{
			UStaticMeshComponent* SM = NewObject<UStaticMeshComponent>(this);
			SM->SetStaticMesh(M);
			if (!Col.IsEmpty())
			{
				UMaterialInterface* Mat = FlatMat(Col, Rough, Glow);
				for (int32 s = 0; s < FMath::Max(1, M->GetStaticMaterials().Num()); ++s) SM->SetMaterial(s, Mat);
			}
			if (bCollide) SM->SetCollisionProfileName(TEXT("BlockAll"));
			else { SM->SetCollisionEnabled(ECollisionEnabled::NoCollision); SM->SetCanEverAffectNavigation(false); }
			SM->SetCastShadow(bShadow);
			if (Lens == TEXT("only")) SM->bVisibleInSceneCaptureOnly = true;
			else if (Lens == TEXT("hide")) SM->bHiddenInSceneCapture = true;
			C = SM;
		}
		else C = NewObject<USceneComponent>(this);
		C->SetupAttachment(Parent);
		Pt.Loc = At + Step * i;
		Pt.Rot = (R0 + RotStep * i).Quaternion();
		Pt.Scale = Sc;
		C->SetRelativeTransform(FTransform(Pt.Rot, Pt.Loc, Pt.Scale));
		C->RegisterComponent();
		Made.Add(C);
		Pt.C = C;
		Pt.Seed = Hash01(Parts.Num(), 3.f) * 100.f;
		const float Shift = PartDelay + Delay * i;
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("spin")))
		{
			Pt.SpinAxis = Vec(S, TEXT("axis"), FVector::UpVector).GetSafeNormal();
			Pt.SpinRate = Num(S, TEXT("rate"), 90.0);
			Pt.SpinT = ReadTiming(S, EProf::Press);
			if (!S->HasField(TEXT("ease"))) Pt.SpinT.EaseIn = Pt.SpinT.EaseOut = 0.15f;
			Pt.SpinT.Shift += Shift;
			Pt.SpinAngle = Num(S, TEXT("start"), 0.0);
		}
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("move")))
		{
			Pt.Move = Vec(S, TEXT("by"), FVector::ZeroVector) + MoveStep * i;
			Pt.MoveT = ReadTiming(S, EProf::Press);
			Pt.MoveT.Shift += Shift;
		}
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("rock")))
		{
			Pt.RockAxis = Vec(S, TEXT("axis"), FVector(0, 1, 0)).GetSafeNormal();
			Pt.RockAngle = Num(S, TEXT("angle"), 20.0);
			Pt.Jitter = Num(S, TEXT("jitter"), 0.0);
			Pt.RockT = ReadTiming(S, EProf::Sine);
			Pt.RockT.Shift += Shift;
		}
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("pulse")))
		{
			Pt.Pulse = Vec(S, TEXT("by"), FVector(0.1f));
			Pt.PulseT = ReadTiming(S, EProf::Sine);
			Pt.PulseT.Shift += Shift;
		}
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("shake")))
		{
			Pt.Shake = Num(S, TEXT("amount"), 1.0);
			Pt.ShakeT = ReadTiming(S, EProf::Hold);
			Pt.ShakeT.Shift += Shift;
		}
		if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("blink")))
		{
			Pt.bBlink = true;
			Pt.BlinkT = ReadTiming(S, EProf::Step);
			Pt.BlinkT.Shift += Shift;
			if (Pt.BlinkT.Hz > 0.f) Pt.BlinkT.Prof = EProf::Sine;
		}
		Pt.bAnimated = !Pt.SpinAxis.IsZero() || !Pt.Move.IsZero() || !Pt.RockAxis.IsZero() || !Pt.Pulse.IsZero() || Pt.Shake > 0.f || Pt.bBlink;
		if (Pt.bAnimated) C->SetMobility(EComponentMobility::Movable);
		Parts.Add(Pt);
		if (i == 0)
		{
			const FString Id = Str(O, TEXT("id"));
			if (!Id.IsEmpty()) Ids.Add(Id, C);
		}
	}
}

void ANSMachine::ReadFlow(const TSharedPtr<FJsonObject>& O)
{
	if (!O.IsValid()) return;
	FFlow F;
	for (const TSharedPtr<FJsonValue>& P : Arr(O, TEXT("path")))
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (P->TryGetArray(A) && A) F.Pts.Add(ToVec(*A, FVector::ZeroVector));
	}
	if (F.Pts.Num() < 2) return;
	F.bLoop = Bool(O, TEXT("loop"), false);
	if (F.bLoop) { const FVector First = F.Pts[0]; F.Pts.Add(First); }
	F.Cum.Add(0.f);
	for (int32 i = 1; i < F.Pts.Num(); ++i) F.Cum.Add(F.Cum.Last() + FVector::Dist(F.Pts[i - 1], F.Pts[i]));
	F.Len = F.Cum.Last();
	F.Speed = Num(O, TEXT("speed"), 40.0);
	F.Gap = FMath::Max(1.0, Num(O, TEXT("gap"), 20.0));
	F.T = ReadTiming(O, EProf::Press);
	if (!O->HasField(TEXT("ease"))) F.T.EaseIn = F.T.EaseOut = 0.2f;
	if (const TSharedPtr<FJsonObject> S = Obj(O, TEXT("step")))
	{
		F.Pitch = Num(S, TEXT("pitch"), F.Gap);
		F.T = ReadTiming(S, EProf::Press);
		if (!F.T.bWindow) { F.T.bWindow = true; F.T.From = 0.f; F.T.To = 0.4f; }
	}
	if (F.bLoop) F.Gap = F.Len / FMath::Max(1, FMath::RoundToInt(F.Len / F.Gap));
	F.Jitter = Vec(O, TEXT("jitter"), FVector::ZeroVector);
	F.Tumble = Num(O, TEXT("tumble"), 0.0);
	F.bRandomYaw = Bool(O, TEXT("random_yaw"), false);
	F.bAlign = Bool(O, TEXT("align"), false);
	F.Side = Vec(O, TEXT("side"), FVector::ZeroVector);
	if (!F.Side.IsZero()) F.bAlign = true;
	F.Grow = Num(O, TEXT("grow"), 0.0);
	F.Shrink = Num(O, TEXT("shrink"), 0.0);
	F.Seed = Num(O, TEXT("seed"), Flows.Num() * 13.0 + 1.0);
	auto AddLayer = [&](const TSharedPtr<FJsonObject>& L, float S0, float S1)
	{
		FVector ShapeScale;
		UStaticMesh* M = MeshOf(L, ShapeScale);
		if (!M) return;
		FLayer Ly;
		Ly.ISM = NewObject<UInstancedStaticMeshComponent>(this);
		Ly.ISM->SetStaticMesh(M);
		Ly.ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ly.ISM->SetCanEverAffectNavigation(false);
		Ly.ISM->SetCastShadow(Bool(L, TEXT("shadow"), false));
		Ly.ISM->SetMobility(EComponentMobility::Movable);
		const FString Col = Str(L, TEXT("color"));
		if (!Col.IsEmpty())
		{
			UMaterialInterface* Mat = FlatMat(Col, Num(L, TEXT("rough"), 0.5), Num(L, TEXT("glow"), 0.0));
			for (int32 s = 0; s < FMath::Max(1, M->GetStaticMaterials().Num()); ++s) Ly.ISM->SetMaterial(s, Mat);
		}
		const FString Lens = Str(L, TEXT("lens"));
		if (Lens == TEXT("only")) Ly.ISM->bVisibleInSceneCaptureOnly = true;
		else if (Lens == TEXT("hide")) Ly.ISM->bHiddenInSceneCapture = true;
		Ly.ISM->SetupAttachment(RootComponent);
		Ly.ISM->RegisterComponent();
		Made.Add(Ly.ISM);
		Ly.S0 = S0; Ly.S1 = S1;
		Ly.Offset = Vec(L, TEXT("offset"), FVector::ZeroVector);
		Ly.Rot = Rot(L, TEXT("rot")).Quaternion();
		Ly.Scale = Vec(L, TEXT("scale"), FVector::OneVector) * ShapeScale;
		F.Layers.Add(Ly);
	};
	AddLayer(O, Num(O, TEXT("from"), -1e9), Num(O, TEXT("until"), 1e9));
	for (const TSharedPtr<FJsonValue>& V : Arr(O, TEXT("layers")))
	{
		const TSharedPtr<FJsonObject> L = V->AsObject();
		AddLayer(L, Num(L, TEXT("from"), -1e9), Num(L, TEXT("until"), 1e9));
	}
	Flows.Add(MoveTemp(F));
}

FVector ANSMachine::FFlow::At(float S, FVector* Dir) const
{
	S = FMath::Clamp(S, 0.f, Len);
	int32 i = 1;
	while (i < Cum.Num() - 1 && Cum[i] < S) ++i;
	const float Seg = FMath::Max(Cum[i] - Cum[i - 1], 1e-3f);
	const float A = (S - Cum[i - 1]) / Seg;
	if (Dir) *Dir = (Pts[i] - Pts[i - 1]).GetSafeNormal();
	return FMath::Lerp(Pts[i - 1], Pts[i], A);
}

void ANSMachine::ReadFx(const TSharedPtr<FJsonObject>& O)
{
	if (!O.IsValid()) return;
	FFx F;
	const FString K = Str(O, TEXT("kind"), TEXT("puff")).ToLower();
	F.Kind = K == TEXT("drip") ? FFx::EKind::Drip : K == TEXT("stream") ? FFx::EKind::Stream : FFx::EKind::Puff;
	F.At = Vec(O, TEXT("at"), FVector::ZeroVector);
	F.T = ReadTiming(O, EProf::Hold);
	const FString Col = Str(O, TEXT("color"), F.Kind == FFx::EKind::Puff ? TEXT("#F4F4F0") : TEXT("#C9A23A"));
	UMaterialInterface* Mat = FlatMat(Col, Num(O, TEXT("rough"), F.Kind == FFx::EKind::Puff ? 0.9 : 0.25), Num(O, TEXT("glow"), 0.0));
	if (F.Kind == FFx::EKind::Stream)
	{
		F.End = Vec(O, TEXT("to"), F.At - FVector(0, 0, 100));
		F.Width = Num(O, TEXT("width"), 4.0);
		F.Wobble = Num(O, TEXT("wobble"), 0.12);
		F.Beam = NewObject<UStaticMeshComponent>(this);
		F.Beam->SetStaticMesh(NS::Shape(TEXT("Cylinder")));
		F.Beam->SetMaterial(0, Mat);
		F.Beam->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		F.Beam->SetCanEverAffectNavigation(false);
		F.Beam->SetCastShadow(false);
		F.Beam->SetMobility(EComponentMobility::Movable);
		F.Beam->SetupAttachment(RootComponent);
		F.Beam->RegisterComponent();
		Made.Add(F.Beam);
		Fx.Add(MoveTemp(F));
		return;
	}
	const bool bDrip = F.Kind == FFx::EKind::Drip;
	F.Dir = Vec(O, TEXT("dir"), bDrip ? FVector::ZeroVector : FVector::UpVector).GetSafeNormal();
	F.Speed = Num(O, TEXT("speed"), bDrip ? 0.0 : 60.0);
	F.Spread = Num(O, TEXT("spread"), bDrip ? 2.0 : 14.0);
	F.Rate = Num(O, TEXT("rate"), bDrip ? 2.0 : 5.0);
	F.Burst = Num(O, TEXT("burst"), 0.0);
	F.Life = Num(O, TEXT("life"), bDrip ? 2.0 : 1.4);
	const TArray<TSharedPtr<FJsonValue>> Sz = Arr(O, TEXT("size"));
	if (Sz.Num() >= 2) { F.Size0 = Sz[0]->AsNumber(); F.Size1 = Sz[1]->AsNumber(); }
	else F.Size0 = F.Size1 = Num(O, TEXT("size"), bDrip ? 0.035 : 0.2);
	if (Sz.Num() < 2 && !bDrip) F.Size0 = F.Size1 * 0.35f;
	F.Gravity = Num(O, TEXT("gravity"), bDrip ? 980.0 : 0.0);
	F.Drag = Num(O, TEXT("drag"), bDrip ? 0.0 : 0.6);
	F.Radius = Num(O, TEXT("radius"), 0.0);
	F.KillZ = Num(O, TEXT("kill_z"), bDrip ? 0.0 : -1e9);
	F.Max = Num(O, TEXT("max"), 60.0);
	FVector ShapeScale;
	UStaticMesh* M = MeshOf(O, ShapeScale);
	F.ISM = NewObject<UInstancedStaticMeshComponent>(this);
	F.ISM->SetStaticMesh(M ? M : NS::Shape(TEXT("Sphere")));
	if (!M || O->HasField(TEXT("color"))) F.ISM->SetMaterial(0, Mat);
	F.ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	F.ISM->SetCanEverAffectNavigation(false);
	F.ISM->SetCastShadow(false);
	F.ISM->SetMobility(EComponentMobility::Movable);
	F.ISM->SetupAttachment(RootComponent);
	F.ISM->RegisterComponent();
	Made.Add(F.ISM);
	Fx.Add(MoveTemp(F));
}

void ANSMachine::ReadSound(const TSharedPtr<FJsonObject>& O)
{
	if (!O.IsValid()) return;
	FSnd S;
	S.Name = Str(O, TEXT("name"));
	if (S.Name.IsEmpty()) return;
	S.At = Vec(O, TEXT("at"), FVector(0, 0, 150));
	S.T = Num(O, TEXT("t"), 0.0);
	S.Volume = Num(O, TEXT("volume"), 0.5);
	S.Pitch = Num(O, TEXT("pitch"), 1.0);
	S.PitchJit = Num(O, TEXT("pitch_jit"), 0.05);
	S.Range = Num(O, TEXT("range"), 1800.0);
	S.bLoop = Bool(O, TEXT("loop"), false);
	if (S.bLoop)
	{
		if (USoundBase* Snd = NS::Sound(*S.Name))
		{
			S.AC = UGameplayStatics::SpawnSoundAttached(Snd, RootComponent, NAME_None, S.At, EAttachLocation::KeepRelativeOffset,
				false, S.Volume, S.Pitch, FMath::FRand() * 4.f, NS::Attenuation(S.Range), nullptr, false);
			if (S.AC) Made.Add(S.AC);
		}
	}
	Sounds.Add(S);
}

void ANSMachine::ReadLight(const TSharedPtr<FJsonObject>& O, TMap<FString, USceneComponent*>& Ids)
{
	if (!O.IsValid()) return;
	FLight L;
	L.L = NewObject<UPointLightComponent>(this);
	USceneComponent* Parent = RootComponent;
	if (USceneComponent** P = Ids.Find(Str(O, TEXT("parent")))) Parent = *P;
	L.L->SetupAttachment(Parent);
	L.L->SetRelativeLocation(Vec(O, TEXT("at"), FVector(0, 0, 100)));
	L.L->SetMobility(EComponentMobility::Movable);
	L.L->SetIntensityUnits(ELightUnits::Candelas);
	L.Cd = Num(O, TEXT("cd"), 10.0);
	L.L->SetIntensity(L.Cd);
	L.L->SetLightColor(NS::Hex(*Str(O, TEXT("color"), TEXT("FFC877")).Replace(TEXT("#"), TEXT(""))));
	L.L->SetAttenuationRadius(Num(O, TEXT("radius"), 500.0));
	L.L->SetCastShadows(Bool(O, TEXT("shadows"), false));
	L.L->SetSourceRadius(Num(O, TEXT("source"), 6.0));
	L.L->SetVolumetricScatteringIntensity(Num(O, TEXT("scatter"), 0.4));
	L.L->RegisterComponent();
	Made.Add(L.L);
	L.Flicker = Num(O, TEXT("flicker"), 0.0);
	L.Seed = Hash01(Lights.Num(), 5.f) * 50.f;
	if (const TSharedPtr<FJsonObject> B = Obj(O, TEXT("blink")))
	{
		L.bBlink = true;
		L.BlinkT = ReadTiming(B, EProf::Step);
		if (L.BlinkT.Hz > 0.f) L.BlinkT.Prof = EProf::Sine;
	}
	Lights.Add(L);
}

void ANSMachine::SetActive(bool bOn)
{
	bActive = bOn;
	for (FSnd& S : Sounds)
	{
		if (!S.AC) continue;
		if (bOn && !S.AC->IsPlaying()) S.AC->Play(FMath::FRand() * 4.f);
		else if (!bOn) S.AC->Stop();
	}
	for (FFx& F : Fx)
	{
		F.Live.Reset();
		if (F.ISM) F.ISM->ClearInstances();
		if (F.Beam) F.Beam->SetVisibility(false);
	}
}

void ANSMachine::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bBuilt) return;
	Clock += Dt;
	const float P = CyclePhase();
	const bool bNear = FVector::DistSquared(CameraAt(GetWorld()), GetActorLocation()) < FMath::Square(ActiveRange);
	if (bNear != bActive) SetActive(bNear);
	if (bActive)
	{
		// behind a wall (nothing of it drawn lately): keep the clock and the noise going, skip moving the bits
		// (a machine that's only effects, a steam leak, has nothing drawn to go by: it always runs)
		if (Parts.Num() == 0 || WasRecentlyRendered(0.3f) || !bWasSeen)
		{
			TickParts(Dt, P);
			TickFlows(Dt, P);
			TickFx(Dt, P);
			TickLights(P);
			bWasSeen = true;
		}
		TickSounds(P);
	}
	PrevPhase = P;
}

void ANSMachine::TickParts(float Dt, float P)
{
	const float Time = Clock + PhaseOffset;
	for (FPart& Pt : Parts)
	{
		if (!Pt.bAnimated || !Pt.C) continue;
		FQuat Q = Pt.Rot;
		FVector L = Pt.Loc, S = Pt.Scale;
		if (!Pt.SpinAxis.IsZero())
		{
			Pt.SpinAngle = FMath::Fmod(Pt.SpinAngle + Pt.SpinRate * Pt.SpinT.Gate(P) * Dt, 360.f);
			Q = Q * FQuat(Pt.SpinAxis, FMath::DegreesToRadians(Pt.SpinAngle));
		}
		if (!Pt.RockAxis.IsZero())
		{
			float A = Pt.RockAngle * Pt.RockT.Eval(P, Time);
			if (Pt.Jitter > 0.f) A += Pt.Jitter * FMath::PerlinNoise1D(Time * 3.1f + Pt.Seed);
			Q = Q * FQuat(Pt.RockAxis, FMath::DegreesToRadians(A));
		}
		if (!Pt.Move.IsZero()) L += Pt.Rot.RotateVector(Pt.Move) * Pt.MoveT.Eval(P, Time);
		if (Pt.Shake > 0.f)
		{
			const float G = Pt.ShakeT.bWindow ? Pt.ShakeT.Gate(P) : 1.f;
			L += FVector(FMath::PerlinNoise1D(Time * 23.f + Pt.Seed), FMath::PerlinNoise1D(Time * 19.f + Pt.Seed + 7.f),
				FMath::PerlinNoise1D(Time * 29.f + Pt.Seed + 3.f)) * Pt.Shake * G;
		}
		if (!Pt.Pulse.IsZero())
		{
			const float V = Pt.PulseT.Eval(P, Time);
			S *= FVector::OneVector + Pt.Pulse * V;
		}
		Pt.C->SetRelativeTransform(FTransform(Q, L, S));
		if (Pt.bBlink)
		{
			const bool bOn = Pt.BlinkT.Prof == EProf::Sine ? Pt.BlinkT.Eval(P, Time) > 0.f : Pt.BlinkT.Eval(P, Time) > 0.5f;
			if (Pt.C->IsVisible() != bOn) Pt.C->SetVisibility(bOn, true);
		}
	}
}

void ANSMachine::TickFlows(float Dt, float P)
{
	const float Time = Clock + PhaseOffset;
	for (FFlow& F : Flows)
	{
		float Off;
		if (F.Pitch > 0.f)
		{
			// one pitch a cycle, eased over the window (and parked for the rest of it)
			const int32 Cyc = FMath::FloorToInt(Time / FMath::Max(Period, 0.05f));
			float Mv;
			if (P < F.T.From) Mv = 0.f;
			else if (P >= F.T.To) Mv = 1.f;
			else Mv = NS::Smooth((P - F.T.From) / FMath::Max(F.T.To - F.T.From, 1e-3f));
			Off = F.Pitch * (Cyc + Mv);
		}
		else
		{
			F.Dist += F.Speed * F.T.Gate(P) * Dt;
			Off = F.Dist;
		}
		for (FLayer& L : F.Layers) L.ISM->ClearInstances();
		auto Place = [&](int32 N, float S)
		{
			FVector Dir;
			FVector Pos = F.At(S, &Dir);
			FQuat Q = !F.bAlign ? FQuat::Identity : !F.Side.IsZero() ? FRotationMatrix::MakeFromXY(Dir, F.Side).ToQuat()
				: FRotationMatrix::MakeFromX(Dir).ToQuat();
			if (F.bRandomYaw) Q = Q * FQuat(FVector::UpVector, Hash01(N, F.Seed + 1.f) * 2.f * PI);
			if (F.Tumble != 0.f)
				Q = Q * FQuat(FVector(Hash01(N, F.Seed + 2.f) - 0.5f, 0.5f, Hash01(N, F.Seed + 3.f) - 0.5f).GetSafeNormal(),
					FMath::DegreesToRadians(F.Tumble * Time + Hash01(N, F.Seed + 4.f) * 360.f));
			if (!F.Jitter.IsZero())
				Pos += FVector(Hash01(N, F.Seed + 5.f) * 2.f - 1.f, Hash01(N, F.Seed + 6.f) * 2.f - 1.f, Hash01(N, F.Seed + 7.f) * 2.f - 1.f) * F.Jitter;
			float Sc = 1.f;
			if (F.Grow > 0.f) Sc *= NS::Smooth(S / F.Grow);
			if (F.Shrink > 0.f && !F.bLoop) Sc *= NS::Smooth((F.Len - S) / F.Shrink);
			if (Sc <= 0.01f) return;
			for (FLayer& L : F.Layers)
				if (S >= L.S0 && S < L.S1)
					L.ISM->AddInstance(FTransform(Q * L.Rot, Pos + Q.RotateVector(L.Offset), L.Scale * Sc), false);
		};
		if (F.bLoop)
		{
			const int32 N = FMath::Max(1, FMath::RoundToInt(F.Len / F.Gap));
			for (int32 n = 0; n < N; ++n) Place(n, FMath::Fmod(Off + n * F.Gap, F.Len));
		}
		else
		{
			const int32 NMax = FMath::FloorToInt(Off / F.Gap), NMin = FMath::CeilToInt((Off - F.Len) / F.Gap);
			for (int32 n = NMin; n <= NMax; ++n) Place(n, Off - n * F.Gap);
		}
	}
}

void ANSMachine::TickFx(float Dt, float P)
{
	const float Time = Clock + PhaseOffset;
	for (FFx& F : Fx)
	{
		if (F.Kind == FFx::EKind::Stream)
		{
			const bool bOn = F.T.Gate(P) > 0.5f;
			if (F.Beam->IsVisible() != bOn) F.Beam->SetVisibility(bOn);
			if (!bOn) continue;
			const FVector D = F.End - F.At;
			const float Len = D.Size(), W = 1.f + FMath::Sin(Time * 29.f) * F.Wobble;
			F.Beam->SetRelativeTransform(FTransform(FRotationMatrix::MakeFromZ(D.GetSafeNormal()).ToQuat(), (F.At + F.End) * 0.5f,
				FVector(F.Width / 100.f * W, F.Width / 100.f * (2.f - W), Len / 100.f)));
			continue;
		}
		const bool bIn = !F.T.bWindow || F.T.Eval(P, Time) > 0.f;
		auto Spawn = [&]()
		{
			if (F.Live.Num() >= F.Max) return;
			FFx::FP Q;
			Q.P = F.At + (F.Radius > 0.f ? FMath::VRand() * FMath::FRand() * F.Radius : FVector::ZeroVector);
			Q.V = F.Dir * F.Speed + FMath::VRand() * F.Spread;
			Q.Age = 0.f;
			Q.Life = F.Life * FMath::FRandRange(0.75f, 1.2f);
			Q.S = FMath::FRandRange(0.8f, 1.2f);
			F.Live.Add(Q);
		};
		if (F.Burst > 0) { if (bIn && !F.bWasIn) for (int32 i = 0; i < F.Burst; ++i) Spawn(); }
		else if (bIn)
		{
			F.Acc += F.Rate * Dt;
			for (; F.Acc >= 1.f; F.Acc -= 1.f) Spawn();
		}
		F.bWasIn = bIn;
		F.ISM->ClearInstances();
		for (int32 i = F.Live.Num() - 1; i >= 0; --i)
		{
			FFx::FP& Q = F.Live[i];
			Q.Age += Dt;
			Q.V.Z -= F.Gravity * Dt;
			Q.V *= FMath::Max(0.f, 1.f - F.Drag * Dt);
			Q.P += Q.V * Dt;
			if (Q.Age > Q.Life || Q.P.Z < F.KillZ) { F.Live.RemoveAtSwap(i); continue; }
			const float A = Q.Age / Q.Life;
			float S = FMath::Lerp(F.Size0, F.Size1, FMath::Sqrt(A)) * Q.S;
			if (A < 0.08f) S *= A / 0.08f;
			if (A > 0.82f) S *= (1.f - A) / 0.18f;
			F.ISM->AddInstance(FTransform(FRotator::ZeroRotator, Q.P, FVector(S)), false);
		}
	}
}

void ANSMachine::TickSounds(float P)
{
	const FTransform& W = GetActorTransform();
	for (FSnd& S : Sounds)
	{
		if (S.bLoop) continue;
		const bool bCross = P >= PrevPhase ? (PrevPhase < S.T && S.T <= P) : (S.T > PrevPhase || S.T <= P);
		if (bCross)
			NS::Play(this, *S.Name, W.TransformPosition(S.At), S.Volume, S.Pitch * (1.f + FMath::FRandRange(-S.PitchJit, S.PitchJit)), S.Range);
	}
}

void ANSMachine::TickLights(float P)
{
	const float Time = Clock + PhaseOffset;
	for (FLight& L : Lights)
	{
		float I = L.Cd;
		if (L.Flicker > 0.f) I *= FMath::Max(0.f, 1.f + L.Flicker * FMath::PerlinNoise1D(Time * 7.3f + L.Seed));
		if (L.bBlink) I *= (L.BlinkT.Prof == EProf::Sine ? L.BlinkT.Eval(P, Time) > 0.f : L.BlinkT.Eval(P, Time) > 0.5f) ? 1.f : 0.f;
		L.L->SetIntensity(I);
	}
}

int32 ANSMachine::ReloadAll(UWorld* W)
{
	GFiles.Reset();
	int32 N = 0;
	if (!W) return 0;
	for (TActorIterator<ANSMachine> It(W); It; ++It) { It->Build(); ++N; }
	return N;
}

static FAutoConsoleCommandWithWorldAndArgs GNsMachines(TEXT("ns.Machines"), TEXT("ns.Machines reload|list: rebuild every machine from Data/machines (edit the JSON while it runs), or list them"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		if (!W) return;
		if (Args.Num() > 0 && Args[0] == TEXT("list"))
		{
			for (TActorIterator<ANSMachine> It(W); It; ++It)
				UE_LOG(LogNightShift, Warning, TEXT("machine %s at %s phase %.2f"), *It->Kind, *It->GetActorLocation().ToCompactString(), It->CyclePhase());
			return;
		}
		UE_LOG(LogNightShift, Warning, TEXT("machines rebuilt: %d"), ANSMachine::ReloadAll(W));
	}));

// ============================================================================================ strip curtain
ANSStripCurtain::ANSStripCurtain()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Strips = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Strips"));
	Strips->SetupAttachment(RootComponent);
	Strips->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Strips->SetCanEverAffectNavigation(false);
	Strips->SetCastShadow(false);
	Bar = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bar"));
	Bar->SetupAttachment(RootComponent);
	Bar->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Bar->SetCanEverAffectNavigation(false);
}

void ANSStripCurtain::BeginPlay()
{
	Super::BeginPlay();
	Strips->SetStaticMesh(NS::Shape(TEXT("Cube")));
	// see-through tinted plastic (M_Plastic, Tools/ns_assets.py), so the machinery shows through the doorway
	if (UMaterialInterface* Plastic = NS::Mat(TEXT("M_Plastic")))
	{
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Plastic, this);
		MID->SetVectorParameterValue(TEXT("Color"), Color);
		MID->SetScalarParameterValue(TEXT("Opacity"), Opacity);
		Strips->SetMaterial(0, MID);
	}
	else Strips->SetMaterial(0, NS::Flat(this, Color, 0.25f, 0.f));
	Bar->SetStaticMesh(NS::Shape(TEXT("Cube")));
	Bar->SetMaterial(0, NS::Flat(this, NS::Hex(TEXT("6C7882")), 0.4f, 0.f));
	Bar->SetRelativeLocation(FVector(0, 0, Height + 4.f));
	Bar->SetRelativeScale3D(FVector(0.1f, (Width + 10.f) / 100.f, 0.08f));
	const int32 N = FMath::Max(1, FMath::RoundToInt(Width / StripWidth));
	Ang.Init(0.f, N);
	Vel.Init(0.f, N);
	Rustle = 1.f;          // pose once
}

void ANSStripCurtain::Tick(float Dt)
{
	Super::Tick(Dt);
	T += Dt;
	const FTransform& W = GetActorTransform();
	// who's walking through: the janitor and the people
	struct FPusher { FVector Q, V; };
	TArray<FPusher, TInlineAllocator<4>> Push;
	const FVector Cam = CameraAt(GetWorld());
	const bool bNear = FVector::DistSquared(Cam, GetActorLocation()) < FMath::Square(2500.f);
	if (!bNear && Rustle <= 0.f) return;
	auto Consider = [&](const AActor* A)
	{
		if (!A) return;
		const FVector Q = W.InverseTransformPosition(A->GetActorLocation());
		if (FMath::Abs(Q.X) < 90.f && FMath::Abs(Q.Y) < Width * 0.5f + 60.f && Q.Z > -120.f && Q.Z < Height)
			Push.Add({ Q, W.InverseTransformVector(A->GetVelocity()) });
	};
	if (const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0)) Consider(P);
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) Consider(*It);
	const int32 N = Ang.Num();
	const float Len = Height - 3.f;
	float Moving = 0.f;
	Strips->ClearInstances();
	for (int32 i = 0; i < N; ++i)
	{
		const float Y = (i - (N - 1) * 0.5f) * StripWidth;
		float Target = 0.f;
		for (const FPusher& Pp : Push)
		{
			const float Wy = FMath::Clamp(1.f - (FMath::Abs(Pp.Q.Y - Y) - 20.f) / 40.f, 0.f, 1.f);
			const float Wx = FMath::Clamp(1.f - FMath::Abs(Pp.Q.X) / 90.f, 0.f, 1.f);
			const float Dir = FMath::Abs(Pp.V.X) > 15.f ? FMath::Sign(Pp.V.X) : (Pp.Q.X < 0.f ? 1.f : -1.f);
			const float A = 72.f * Wy * NS::Smooth(Wx) * Dir;
			if (FMath::Abs(A) > FMath::Abs(Target)) Target = A;
		}
		const float Acc = (Target - Ang[i]) * 70.f - Vel[i] * 7.f;
		Vel[i] += Acc * Dt;
		Ang[i] += Vel[i] * Dt;
		Moving = FMath::Max(Moving, FMath::Abs(Ang[i]) + FMath::Abs(Vel[i]) * 0.1f);
		const float A = Ang[i] + 1.2f * FMath::Sin(T * 1.3f + i * 1.7f);
		const float R = FMath::DegreesToRadians(A);
		// pivot at the bar: the strip's middle swings round it
		Strips->AddInstance(FTransform(FRotator(A, 0, 0), FVector(FMath::Sin(R) * Len * 0.5f, Y, Height - FMath::Cos(R) * Len * 0.5f),
			FVector(0.006f, (StripWidth - 1.5f) / 100.f, Len / 100.f)), false);
	}
	Rustle = (bNear || Moving > 0.5f) ? 1.f : 0.f;
}
