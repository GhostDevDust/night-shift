#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSQuests.h"
#include "NSGrate.generated.h"

class ANSPlayerController;

/** A sewer grate set into the plant floor: a real hole, a pit and black water under it. The Underground (the people
 *  the broadcast never took) watch from down there. When you're near and nobody else is, a pair of eyes comes up
 *  to the bars, follows you and blinks; a second, smaller pair pokes up now and then. When one of *them* walks
 *  close, the eyes sink out of sight. Press E to crouch and talk, and pass down what's pinned on your quest board
 *  (UNSQuests contacts, Data/quests). Actor origin = floor level at the middle of the hole. */
UCLASS()
class NIGHTSHIFT_API ANSGrate : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSGrate();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(EditAnywhere) FString Contact = TEXT("underground");
	UPROPERTY(EditAnywhere) float Size = 100.f;       // the grate: a whole floor tile over an 80 x 80 hole
	UPROPERTY(EditAnywhere) float Depth = 95.f;       // down to the water
	UPROPERTY(EditAnywhere) float SeeRange = 800.f;   // they come up when you're this close (and it's the nearest grate)
	UPROPERTY(EditAnywhere) float WatchRange = 420.f; // ...and none of them is this close
	/** A stop on the Underground's tunnels (fast travel): an id that's the same every time the level loads, and
	 *  what the stop list calls it. Walk up to a grate once and it's on your list, in any building. */
	UPROPERTY(EditAnywhere) FString StopId;
	UPROPERTY(EditAnywhere) FString StopName;
	/** Which way from the grate you come up (yaw), clear of walls and furniture. */
	UPROPERTY(EditAnywhere) float ArriveYaw = 0.f;
	/** Where you stand (capsule middle) after coming up through this grate, and which way you face (at the grate). */
	FVector ArrivalPoint() const;
	FRotator ArrivalFacing() const;

	/** Invisible: what you walk on and aim at. */
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Lid;

	// --- INSInteractable
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;

	bool EyesUp() const { return Up > 0.8f; }
	/** Where the first pair of eyes is (to look at while you talk). */
	FVector EyesAt() const;
	// --- talking (ANSPlayerController / SNSGrate)
	void BeginTalk(ANSPlayerController* PC);
	void EndTalk();
	bool IsTalking() const { return bTalking; }
	/** Who's talking: 0 the first pair, 1 the second (it comes up to talk). */
	void SetSpeaker(int32 Who);
	/** Sink out of sight for a while. */
	void Duck(float Secs) { DuckT = FMath::Max(DuckT, Secs); }
	/** Say these as subtitles one after another (out in the plant, not in a talk). */
	void Whisper(const TArray<FNSContact::FLine>& Lines, bool bThenDuck = false);
	int32 ContactIndex() const;

private:
	struct FEyes
	{
		USceneComponent* Root = nullptr;
		UStaticMeshComponent* White[2] = { nullptr, nullptr };
		UStaticMeshComponent* Pupil[2] = { nullptr, nullptr };
		UStaticMeshComponent* Lid[2] = { nullptr, nullptr };
		FVector Home = FVector::ZeroVector;
		float Scale = 1.f, Out = 0.f, Blink = 0.f, NextBlink = 2.f, Squint = 0.f;
	};
	FEyes Pair[2];
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	TWeakObjectPtr<ANSPlayerController> Talker;
	bool bTalking = false, bBuilt = false, bVisited = false;
	float Up = 0.f, DuckT = 0.f, SeenT = 0.f, PsstT = 0.f, PipT = 0.f, PipWant = 0.f, T = 0.f, WasUp = 0.f;
	int32 Speaker = 0;
	TArray<FNSContact::FLine> SayQ;
	float SayT = 0.f;
	bool bDuckAfter = false;

	void Build();
	void BuildEyes(FEyes& E, const FVector& Home, float Scale, const TCHAR* Tag);
	void PoseEyes(FEyes& E, float Dt, const FVector& LookAt, bool bTalkingNow);
	bool Watched() const;
	bool NearestToPlayer(const APawn* P) const;
};
