#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "InputActionValue.h"
#include "NSStory.h"
#include "NSCharacter.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class USceneCaptureComponent2D;
class UPointLightComponent;
class UStaticMeshComponent;

/** The janitor, first person. Mop in hand to clean, a Polaroid to photograph what the lens sees. */
UCLASS()
class NIGHTSHIFT_API ANSCharacter : public ACharacter
{
	GENERATED_BODY()
public:
	ANSCharacter();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PIC) override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> ViewRoot;      // hands + tool, rides the camera
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> MopRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> CamRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> LightRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpotLightComponent> HeldLight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> DriverPart;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneCaptureComponent2D> PhotoCapture;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> FlashLight;

	/** What the crosshair is on (an INSInteractable), for the HUD. */
	UPROPERTY() TObjectPtr<AActor> Focus;
	FText FocusPrompt;
	/** Mop target under the crosshair and how hard we're scrubbing (0..1) for the HUD. */
	UPROPERTY() TObjectPtr<class ANSPoop> ScrubTarget;
	bool bScrubbing = false;
	/** A high vent the Mop-Driver can reach, and a hint when something's out of reach. */
	UPROPERTY() TObjectPtr<class ANSVent> ReachVent;
	bool bUnscrewing = false;
	FText ActionLabel;
	float ActionProgress = -1.f;     // <0: no meter

	void OpenLaptop();
	void PlayPickup() { PickupDip = 1.f; }
	bool bInputLocked = false;

	// dev/test hooks
	void TakePhoto();
	void SetUseHeld(bool b) { bUseHeld = b; }
	void Click() { UseStarted(); UseStopped(); }
	void PressInteract() { InteractPressed(); }
	/** Take the camera for a moment and turn it toward something happening. */
	void Cinematic(AActor* Target, float Secs) { CineTarget = Target; CineT = Secs; }
	bool InCinematic() const { return CineT > 0.f; }
	/** Crouch down and keep looking at a point (talking at a sewer grate); StandUp to get back up. */
	void Kneel(const FVector& LookAt) { bKneel = true; KneelLook = LookAt; }
	void StandUp() { bKneel = false; }

	// --- sneaking (stealth jobs)
	/** In a locker, a duct or anywhere guards can't see into. */
	bool IsHiddenFromGuards() const;
	/** Inside a locker (ANSHideCloset): you can look, not walk; E steps out. */
	void HideIn(class ANSHideCloset* Spot);
	void LeaveHide();
	bool IsInLocker() const { return HideSpot.IsValid(); }
	void ToggleCrouch();
	/** Testing: hold a walk direction (forward, right) for this long. */
	void ScriptWalk(float Secs, float Fwd, float Right) { WalkT = Secs; WalkIn = FVector2D(Right, Fwd); }
	// --- blending in (tailing someone): a phone booth, a bench, a shop window. You stay put and look around.
	void BlendIn(class ANSBlendSpot* Spot);
	void StopBlending();
	bool IsBlending() const { return Blend.IsValid(); }
	class ANSBlendSpot* BlendSpot() const { return Blend.Get(); }

	// --- the lens: hold right mouse (left trigger) with the Polaroid to look through it, zoomed in, no flash
	float ZoomAmt = 0.f;          // 0 = normal view .. 1 = all the way in
	bool IsLensUp() const { return ZoomAmt > 0.5f; }
	void SetAimHeld(bool b) { bAimHeld = b; }
	/** The photo's field of view right now (degrees). */
	float PhotoFov() const;

	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;

private:
	UPROPERTY() TObjectPtr<UInputMappingContext> IMC;
	UPROPERTY() TObjectPtr<UInputAction> IA_Move;
	UPROPERTY() TObjectPtr<UInputAction> IA_Look;
	UPROPERTY() TObjectPtr<UInputAction> IA_Jump;
	UPROPERTY() TObjectPtr<UInputAction> IA_Interact;
	UPROPERTY() TObjectPtr<UInputAction> IA_Use;
	UPROPERTY() TObjectPtr<UInputAction> IA_Sprint;
	UPROPERTY() TObjectPtr<UInputAction> IA_Tool1;
	UPROPERTY() TObjectPtr<UInputAction> IA_Tool2;
	UPROPERTY() TObjectPtr<UInputAction> IA_Holster;
	UPROPERTY() TObjectPtr<UInputAction> IA_Tool3;
	UPROPERTY() TObjectPtr<UInputAction> IA_Crouch;
	UPROPERTY() TObjectPtr<UInputAction> IA_Aim;
	void BuildInput();

	void Move(const FInputActionValue& V);
	void Look(const FInputActionValue& V);
	void InteractPressed();
	void UseStarted();
	void UseStopped();
	void SprintOn() { bSprint = true; }
	void SprintOff() { bSprint = false; }
	void Tool1();
	void Tool2();
	void Holster();
	void Tool3();
	void PlaceTapeLight();

	void BuildViewModel();
	void UpdateFocus();
	void UpdateViewModel(float Dt);

	bool bUseHeld = false;
	TWeakObjectPtr<AActor> CineTarget;
	bool bKneel = false;
	FVector KneelLook = FVector::ZeroVector;
	float KneelAmt = 0.f, KneelLean = 0.f;
	float CamZ = 66.f;
	float WalkT = 0.f;
	FVector2D WalkIn = FVector2D::ZeroVector;                       // eye height above the capsule's middle (crouching drops it)
	TWeakObjectPtr<class ANSHideCloset> HideSpot;
	TWeakObjectPtr<class ANSBlendSpot> Blend;
	bool bAimHeld = false;
	void AimOn() { bAimHeld = true; }
	void AimOff() { bAimHeld = false; }
	float CineT = 0.f;
	bool bSprint = false;
	float BobT = 0.f, BobAmt = 0.f, ScrubT = 0.f, ScrubAmt = 0.f, PickupDip = 0.f, Snap = 0.f, PhotoCooldown = 0.f;
	float ToolBlend = 0.f;     // (unused)
	ENSTool ShownTool = ENSTool::None;
	float SwapDown = 0.f, ReachAmt = 0.f, TwistT = 0.f;
	float LowerAmt = 1.f;      // 1 = nothing in hand (lowered out of view)
	FVector2D LookSway = FVector2D::ZeroVector;
};
