#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSQuestBoard.generated.h"

class UCameraComponent;
class USpotLightComponent;
class UStaticMeshComponent;
class UTextureRenderTarget2D;
class ANSPlayerController;
class FWidgetRenderer;

/** The quest board. From the room it's a painting in a gold frame: a heroic janitor, "CLEANLINESS IS GODLINESS".
 *  Press E and the canvas slides straight out of its frame, turns round clear of the wall and slides back in as a cork
 *  board with your notes, photos and red string. Whatever you learned out in the plant (UNSQuests: overheard, photographed)
 *  gets written up in front of you and pinned here. Leave and it revolves back to the painting.
 *  Actor +X points out of the wall; the origin is on the wall at the board's centre height. */
UCLASS()
class NIGHTSHIFT_API ANSQuestBoard : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSQuestBoard();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;
	virtual void Tick(float Dt) override;

	UPROPERTY(EditAnywhere) float Width = 128.f;      // the canvas, cm (the painting is 4:3)
	UPROPERTY(EditAnywhere) float Height = 96.f;
	UPROPERTY(EditAnywhere) float ViewDist = 180.f;   // quest-mode camera, out from the wall
	UPROPERTY(EditAnywhere) float ViewFov = 62.f;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Spin;          // the canvas revolves on this
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Stretcher;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Painting;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Cork;
	/** Cards go on this: X out of the cork, Y the viewer's left, Z up. */
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Pinboard;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrameTop;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrameBottom;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrameLeft;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrameRight;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LampArm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LampShade;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USpotLightComponent> Lamp;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> View;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Pencil;

	// --- INSInteractable
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;

	// --- quest mode (ANSPlayerController drives these)
	void Open(ANSPlayerController* PC);
	void Close();
	bool IsOpen() const { return bOpen; }
	/** Closing: the canvas turns back (the board's camera stays on it), then the camera goes home to the pawn. */
	static constexpr float CloseSecs = 1.15f;
	static constexpr float HomeBlend = 0.65f;
	/** Revolving, or writing something up / pinning it: browsing waits. */
	bool IsBusy() const;
	/** Finish whatever's being written and pinned right now (Space). */
	void SkipAhead();
	void HoverAt(const FVector2D& ViewportPixel);
	void ClickAt(const FVector2D& ViewportPixel);
	void Cycle(int32 Dir);
	void Select(int32 Card);
	/** Card indices (UNSQuests::Cards) on the board, in the order they went up. */
	TArray<int32> PinnedCards() const;
	int32 Selected = INDEX_NONE;
	int32 Hovered = INDEX_NONE;
	/** What the janitor is busy doing, for the board screen (empty: free to browse). */
	FString Status() const;

private:
	struct FVis
	{
		int32 Card = INDEX_NONE;
		UStaticMeshComponent* Face = nullptr;
		UStaticMeshComponent* PinHead = nullptr;
		UTextureRenderTarget2D* RT = nullptr;
		FVector2D Size = FVector2D(23.f, 17.25f);   // cm
		class UMaterialInstanceDynamic* Mat = nullptr;
		bool bPhoto = false;
		FIntPoint Px = FIntPoint(384, 288);         // texture
		FVector2D At = FVector2D::ZeroVector;       // board cm, x right, y up
		float Tilt = 0.f, Depth = 0.15f, Lift = 0.f;
		int32 Written = -1;                         // characters drawn so far
		bool bPassedShown = false;                  // drawn with the PASSED DOWN stamp
		bool bPinned = false;
	};
	struct FStringVis
	{
		int32 A = INDEX_NONE, B = INDEX_NONE;       // card indices
		TArray<UStaticMeshComponent*> Segs;
		TArray<FVector> Pts;                        // Pinboard space
		float Grow = 0.f;
	};
	TArray<FVis> Vis;
	TArray<FStringVis> Strings;
	UPROPERTY() TArray<TObjectPtr<UObject>> Keep;    // card textures, materials and parts
	FWidgetRenderer* Renderer = nullptr;
	TWeakObjectPtr<ANSPlayerController> Viewer;

	bool bOpen = false;
	enum class EFlip : uint8 { None, Opening, Closing };
	EFlip Flip = EFlip::None;
	float FlipT = 0.f;
	float Angle = 0.f;                            // canvas yaw: 0 = painting out, 180 = cork out
	float Pull = 0.f;                             // how far the canvas is out of its frame (cm): it turns clear of the wall
	FVector CloseFrom = FVector::ZeroVector;      // where the camera was (off home) when closing started
	float PullDist() const { return Width * 0.5f + 8.f; }
	void PlaceCanvas();

	enum class EAdd : uint8 { None, Raise, Write, Fly, Pin, String, Rest };
	EAdd Add = EAdd::None;
	int32 AddVis = INDEX_NONE;
	float AddT = 0.f, ScribbleT = 0.f;
	FTransform FlyFrom;
	FVector ViewHome;

	void Build();
	int32 FindVis(int32 Card) const;
	FVis MakeVis(int32 Card);
	FVector2D AutoPlace(const FVector2D& Size) const;
	void Draw(FVis& V, int32 Chars);
	FTransform BoardXf(const FVis& V) const;       // world transform of the card on the board
	FTransform HeldXf(const FVis& V) const;        // world transform held up in front of the camera (with its scale)
	void LightHeld(FVis& V, float Held);           // 1: lit like it's in your hands, 0: lit by the board's lamp
	FVector PinPoint(const FVis& V) const;         // Pinboard-space point of the pin head
	void StartNext();
	void Settle(FVis& V);                          // put it on the board, pin it, string it
	void AddStrings(int32 Card, bool bInstant);
	void LayString(FStringVis& S);
	void PlacePencil(const FVis& V, float U);
	bool RayToBoard(const FVector2D& Pixel, FVector& Hit) const;
	int32 CardAt(const FVector& Hit) const;
	float WriteSecs(const FVis& V) const;
};
