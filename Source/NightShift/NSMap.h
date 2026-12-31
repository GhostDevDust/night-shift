#pragma once
#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"
#include "Styling/SlateBrush.h"

class APlayerController;

/** The map (Dec 27, Dustin's ask: "a mini map but kind of crude, like hand drawn, with a red X where you want to go,
 *  a yellow circle where you are, for each level"). Each level has a page drawn by Tools/make_maps.py from the level's
 *  real walls (Tools/maps.ps1): Art/maps/<Level>.png (+ _big.png) and Data/maps/<Level>.json (the world rectangle
 *  the page covers). Loaded at runtime, like the handwriting font. A small card in the bottom left; M (or the
 *  controller's View button) holds it up big. */
namespace NSMap
{
	/** Where you want to go now (a chase's hiding place or way out, the job's next step, night one's objective). */
	bool Target(const UObject* Ctx, const FVector& From, FVector& Out);
	/** This level has a page. */
	bool HasPage(const UObject* Ctx);
	/** Night one's objective, wherever it is (Target routes it via the freight lift when it's on another floor). */
	bool StoryTarget(const UObject* Ctx, const FVector& From, FVector& Out);
}

class SNSMap : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SNSMap) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
		SLATE_ARGUMENT(bool, Big)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual FVector2D ComputeDesiredSize(float) const override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out,
		int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override;
private:
	TWeakObjectPtr<APlayerController> PC;
	bool bBig = false;
};
