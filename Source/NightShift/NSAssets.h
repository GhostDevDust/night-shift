#pragma once
#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"

class UStaticMesh;
class UMaterialInterface;

/** Runtime lookups for the generated content. Meshes live at /Game/NightShift/Meshes/<Name>/<Name> (Tools/gen_meshes.py
 *  + Tools/assets.ps1), materials at /Game/NightShift/Materials. Missing assets return nullptr and log once. */
/** Turn a part's collision off (props that shouldn't block anyone). */
inline void NoCollide(UPrimitiveComponent* C) { C->SetCollisionEnabled(ECollisionEnabled::NoCollision); }

namespace NS
{
	UStaticMesh* Mesh(const TCHAR* Name);
	UStaticMesh* Shape(const TCHAR* Name);           // engine basic shape: Cube, Sphere, Cylinder, Cone, Plane
	UMaterialInterface* Mat(const TCHAR* Name);      // e.g. MI_VC_Matte, M_Flat
	/** A flat-colour dynamic instance of M_Flat. */
	UMaterialInterface* Flat(UObject* Outer, const FLinearColor& Color, float Roughness = 0.7f, float Glow = 0.f);

	/** Make a static mesh component attached to Parent (created in the constructor when bCtor, otherwise at runtime). */
	UStaticMeshComponent* Part(AActor* Owner, USceneComponent* Parent, FName Name, UStaticMesh* Mesh,
		const FVector& Loc = FVector::ZeroVector, const FRotator& Rot = FRotator::ZeroRotator,
		const FVector& Scale = FVector::OneVector, bool bCtor = false);

	/** Ease helpers. */
	inline float Smooth(float T) { T = FMath::Clamp(T, 0.f, 1.f); return T * T * (3.f - 2.f * T); }
	inline float Back(float T) { const float C = 1.70158f; T = FMath::Clamp(T, 0.f, 1.f) - 1.f; return 1.f + (C + 1.f) * T * T * T + C * T * T; }

	FLinearColor Hex(const TCHAR* Hex);

	/** Generated sounds (/Game/NightShift/Sounds/<Name>, Tools/make_sounds.py). Play() is 3D with a soft falloff. */
	class USoundBase* Sound(const TCHAR* Name);
	void Play(const UObject* Ctx, const TCHAR* Name, const FVector& At, float Volume = 1.f, float Pitch = 1.f, float Range = 2500.f);
	void Play2D(const UObject* Ctx, const TCHAR* Name, float Volume = 1.f, float Pitch = 1.f);
	/** The soft spherical falloff Play() uses, out to Range cm (shared, made once per range). */
	class USoundAttenuation* Attenuation(float Range);
}
