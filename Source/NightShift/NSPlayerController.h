#pragma once
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameModeBase.h"
#include "NSPlayerController.generated.h"

class SNSHud;
class SNSLaptop;

/** A place the pause menu can take you (Dec 31): a level, started fresh, then set up by console commands. */
struct FNSWarpSpot
{
	FString Group, Name, Blurb, Map;
	TArray<FString> Cmds;    // run once the level's up; "+secs cmd" runs it that much later
	bool bFresh = false;      // a new game from here (everything else keeps your progress)
};

UCLASS()
class NIGHTSHIFT_API ANSPlayerController : public APlayerController
{
	GENERATED_BODY()
public:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;
	void OpenLaptop(int32 Tab = -1);
	void CloseLaptop();
	void OpenRps();
	void PickRps(int32 Hand);
	/** Quest mode: the board's camera, the board screen, the mouse. */
	void OpenBoard(class ANSQuestBoard* Board);
	void CloseBoard();
	bool IsBoardOpen() const { return BoardWidget.IsValid(); }
	class ANSQuestBoard* GetOpenBoard() const { return OpenedBoard.Get(); }
	/** Crouched at a sewer grate, talking to the Underground. */
	void OpenGrate(class ANSGrate* Grate);
	void CloseGrate();
	bool IsGrateOpen() const { return GrateWidget.IsValid(); }
	TSharedPtr<class SNSGrate> GetGrateWidget() const { return GrateWidget; }
	/** Through the Underground's tunnels to the grate with this stop id (fade out, come up there, fade in). */
	void TravelTo(const FString& StopId);
	bool IsTravelling() const { return TravelPhase != 0; }
	virtual void PlayerTick(float Dt) override;
	bool IsLaptopOpen() const { return LaptopWidget.IsValid(); }
	/** Hide the HUD for clean model shots (testing). */
	void SetHudVisible(bool bOn);
	/** The pause menu (Esc / Start): resume, travel anywhere for a demo, quit. The game stops while it's up. */
	void OpenPause();
	void ClosePause();
	bool IsPauseOpen() const { return PauseWidget.IsValid(); }
	static const TArray<FNSWarpSpot>& WarpSpots();
	/** Go to WarpSpots()[Index]: a fresh start in that level, set up for the demo. */
	void WarpTo(int32 Index);
	void PauseTravelPage();
private:
	TSharedPtr<SNSHud> HudWidget;
	TSharedPtr<SNSLaptop> LaptopWidget;
	TSharedPtr<class SWidget> LaptopWrap;
	TSharedPtr<class SNSRps> RpsWidget;
	TSharedPtr<class SNSBoard> BoardWidget;
	TWeakObjectPtr<class ANSQuestBoard> OpenedBoard;
	TSharedPtr<class SNSGrate> GrateWidget;
	TSharedPtr<class SNSPause> PauseWidget;
	FString WarpToast;              // said once the fade-in after a warp is over
	void RunWarp(TArray<FString> Cmds);
	TWeakObjectPtr<class ANSGrate> OpenedGrate;
	int32 TravelPhase = 0;          // 1 fading out, 2 fading in
	float TravelT = 0.f;
	FString TravelStop;
	bool bPlaceOnArrival = false;
	bool PlaceAtGrate(const FString& StopId);
	void RpsDone();
};
