#pragma once
#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Styling/SlateBrush.h"

class UNSStory;
class ANSCharacter;
class SBox;

/** Shared look: fonts, colours and rounded brushes. */
namespace NSUI
{
	FSlateFontInfo Font(int32 Size, bool bBold = false);
	const FSlateBrush* Round(const FLinearColor& C, float Radius);
	const FSlateBrush* PhotoBrush(UNSStory* S, int32 Index);     // a brush showing photo N (kept alive)
	extern const FLinearColor Ink, Paper, Pink, Mint, Sun, Sky, Dim;
}

/** In-game HUD: objective card, crosshair + prompt, scrub meter, toasts, hotbar, viewfinder, flash, photo pop-up,
 *  end card. Reads the story subsystem every frame through attributes. */
class SNSHud : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SNSHud) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
private:
	TWeakObjectPtr<APlayerController> PC;
	UNSStory* Story() const;
	ANSCharacter* Janitor() const;
};

/** The laptop: a little desktop OS with Inbox, Post, Craft and Gear. */
class SNSLaptop : public SCompoundWidget
{
public:
	DECLARE_DELEGATE(FOnClose)
	SLATE_BEGIN_ARGS(SNSLaptop) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
		SLATE_ARGUMENT(int32, Tab)
		SLATE_EVENT(FOnClose, OnClose)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& K) override;
	void SetTab(int32 T);
private:
	TWeakObjectPtr<APlayerController> PC;
	FOnClose OnClose;
	int32 Tab = 0;
	int32 Mail = 0;
	int32 SelPhoto = -1;
	int32 SelCaption = 0;
	TSharedPtr<SBox> Content;
	TSharedPtr<SBox> SideBox;
	UNSStory* Story() const;
	void Rebuild();
	TSharedRef<SWidget> TabButton(int32 Index, const FString& Label);
	TSharedRef<SWidget> BuildInbox();
	TSharedRef<SWidget> BuildPost();
	TSharedRef<SWidget> BuildCraft();
	TSharedRef<SWidget> BuildGear();
};

/** Rock, paper, scissors with Gus. Whatever you pick, Gus picks what beats it. */
class SNSRps : public SCompoundWidget
{
public:
	DECLARE_DELEGATE(FOnDone)
	SLATE_BEGIN_ARGS(SNSRps) {}
		SLATE_EVENT(FOnDone, OnDone)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& K) override;
	virtual void Tick(const FGeometry& G, const double Now, const float Dt) override;
	void Pick(int32 Hand);
private:
	FOnDone OnDone;
	int32 Mine = -1, His = -1;
	float RevealT = 0.f, Shake = 0.f;
	TSharedRef<SWidget> HandButton(int32 Hand);
};
