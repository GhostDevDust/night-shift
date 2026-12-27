#include "NSAssets.h"
#include "NightShift.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "Kismet/GameplayStatics.h"

namespace NS
{
	static TMap<FString, TWeakObjectPtr<UObject>> GCache;

	template <typename T>
	static T* LoadCached(const FString& Path)
	{
		if (TWeakObjectPtr<UObject>* Hit = GCache.Find(Path))
		{
			if (Hit->IsValid()) return Cast<T>(Hit->Get());
		}
		T* Obj = LoadObject<T>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Obj)
		{
			static TSet<FString> Warned;
			if (!Warned.Contains(Path)) { Warned.Add(Path); UE_LOG(LogNightShift, Warning, TEXT("missing asset %s"), *Path); }
		}
		GCache.Add(Path, Obj);
		return Obj;
	}

	UStaticMesh* Mesh(const TCHAR* Name)
	{
		return LoadCached<UStaticMesh>(FString::Printf(TEXT("/Game/NightShift/Meshes/%s/%s.%s"), Name, Name, Name));
	}

	UStaticMesh* Shape(const TCHAR* Name)
	{
		return LoadCached<UStaticMesh>(FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name));
	}

	UMaterialInterface* Mat(const TCHAR* Name)
	{
		return LoadCached<UMaterialInterface>(FString::Printf(TEXT("/Game/NightShift/Materials/%s.%s"), Name, Name));
	}

	UMaterialInterface* Flat(UObject* Outer, const FLinearColor& Color, float Roughness, float Glow)
	{
		UMaterialInterface* Base = Mat(TEXT("M_Flat"));
		if (!Base) return nullptr;
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Base, Outer);
		MID->SetVectorParameterValue(TEXT("Color"), Color);
		MID->SetScalarParameterValue(TEXT("Roughness"), Roughness);
		MID->SetScalarParameterValue(TEXT("Glow"), Glow);
		return MID;
	}

	UStaticMeshComponent* Part(AActor* Owner, USceneComponent* Parent, FName Name, UStaticMesh* M,
		const FVector& Loc, const FRotator& Rot, const FVector& Scale, bool bCtor)
	{
		UStaticMeshComponent* C = bCtor ? Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name)
		                                : NewObject<UStaticMeshComponent>(Owner, Name);
		if (bCtor) C->SetupAttachment(Parent);
		else
		{
			C->SetupAttachment(Parent);
			C->RegisterComponent();
		}
		if (M) C->SetStaticMesh(M);
		C->SetRelativeLocationAndRotation(Loc, Rot);
		C->SetRelativeScale3D(Scale);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		return C;
	}

	FLinearColor Hex(const TCHAR* H)
	{
		return FLinearColor(FColor::FromHex(H));
	}

	USoundBase* Sound(const TCHAR* Name)
	{
		return LoadCached<USoundBase>(FString::Printf(TEXT("/Game/NightShift/Sounds/%s.%s"), Name, Name));
	}

	static USoundAttenuation* Atten(float Range)
	{
		static TMap<int32, TStrongObjectPtr<USoundAttenuation>> Cache;
		const int32 Key = FMath::RoundToInt(Range);
		if (TStrongObjectPtr<USoundAttenuation>* A = Cache.Find(Key)) return A->Get();
		USoundAttenuation* A = NewObject<USoundAttenuation>();
		A->Attenuation.bAttenuate = true;
		A->Attenuation.bSpatialize = true;
		A->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		A->Attenuation.AttenuationShapeExtents = FVector(Range * 0.15f, 0, 0);
		A->Attenuation.FalloffDistance = Range;
		A->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		Cache.Add(Key, TStrongObjectPtr<USoundAttenuation>(A));
		return A;
	}

	void Play(const UObject* Ctx, const TCHAR* Name, const FVector& At, float Volume, float Pitch, float Range)
	{
		if (USoundBase* S = Sound(Name)) UGameplayStatics::PlaySoundAtLocation(Ctx, S, At, Volume, Pitch, 0.f, Atten(Range));
	}

	USoundAttenuation* Attenuation(float Range) { return Atten(Range); }

	void Play2D(const UObject* Ctx, const TCHAR* Name, float Volume, float Pitch)
	{
		if (USoundBase* S = Sound(Name)) UGameplayStatics::PlaySound2D(Ctx, S, Volume, Pitch);
	}
}
