#pragma once
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/GameModeBase.h"
#include "NSPlayerController.generated.h"

class SNSHud;
class SNSLaptop;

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
	bool IsLaptopOpen() const { return LaptopWidget.IsValid(); }
	/** Hide the HUD for clean model shots (testing). */
	void SetHudVisible(bool bOn);
private:
	TSharedPtr<SNSHud> HudWidget;
	TSharedPtr<SNSLaptop> LaptopWidget;
	TSharedPtr<class SWidget> LaptopWrap;
	TSharedPtr<class SNSRps> RpsWidget;
	void RpsDone();
};
