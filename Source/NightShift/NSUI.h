#pragma once
#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Styling/SlateBrush.h"
#include "NSQuests.h"

class UNSStory;
class UNSQuests;
class ANSCharacter;
class ANSQuestBoard;
class ANSGrate;
class SBox;
class SVerticalBox;

/** Shared look: fonts, colours and rounded brushes. */
namespace NSUI
{
	FSlateFontInfo Font(int32 Size, bool bBold = false);
	/** Handwriting (Art/fonts/Hand.ttf if there is one, else Indie Flower / Ink Free from Windows, else the UI font). */
	FSlateFontInfo HandFont(int32 Size);
	const FSlateBrush* Round(const FLinearColor& C, float Radius);
	const FSlateBrush* PhotoBrush(UNSStory* S, int32 Index);     // a brush showing photo N (kept alive)
	extern const FLinearColor Ink, Paper, Pink, Mint, Sun, Sky, Dim;
	/** The quest board's cards, drawn into textures (FWidgetRenderer): a scrap of notepad paper with handwriting
	 *  (384x288), and a Polaroid print with a caption scribbled under it (360x432). */
	TSharedRef<SWidget> NoteCard(const FString& Text, const FString& Paper, const FString& InkName, bool bPassed = false);
	TSharedRef<SWidget> PrintCard(UNSStory* S, int32 Photo, const FString& Caption, const FString& InkName, bool bPassed = false);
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
	static bool Ending(const UNSStory* S);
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

/** Quest mode: drawn over the quest board's own camera. Your questlines, the card you're looking at, what to press.
 *  Mouse over / click a card (or A/D) to look closer; Esc or E hangs the painting back. */
class SNSBoard : public SCompoundWidget
{
public:
	DECLARE_DELEGATE(FOnClose)
	SLATE_BEGIN_ARGS(SNSBoard) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
		SLATE_ARGUMENT(TWeakObjectPtr<ANSQuestBoard>, Board)
		SLATE_EVENT(FOnClose, OnClose)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& K) override;
	virtual FReply OnMouseMove(const FGeometry& G, const FPointerEvent& E) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	virtual void Tick(const FGeometry& G, const double Now, const float Dt) override;
private:
	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ANSQuestBoard> Board;
	FOnClose OnClose;
	TSharedPtr<SVerticalBox> QuestList;
	FString ListSig;
	UNSQuests* Quests() const;
	int32 Shown() const;       // the card the panel at the bottom is about
	FVector2D Pixel(const FGeometry& G, const FPointerEvent& E) const;
	void RebuildList();
};

/** Crouched at a sewer grate, talking to the eyes down there (the Underground). They talk first; then you can pass
 *  down anything pinned on your quest board, one card at a time. Click / Space goes on, 1-9 passes, Esc leaves. */
class SNSGrate : public SCompoundWidget
{
public:
	DECLARE_DELEGATE(FOnClose)
	SLATE_BEGIN_ARGS(SNSGrate) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
		SLATE_ARGUMENT(TWeakObjectPtr<ANSGrate>, Grate)
		SLATE_EVENT(FOnClose, OnClose)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& K) override;
	virtual FReply OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E) override;
	/** The next line (they're talking). */
	void Next();
	/** Hand this card (UNSQuests::Cards index) down the grate (from the menu). */
	void PassCard(int32 Card);
	/** The tunnels page (from the menu). */
	void OpenTunnels() { if (bMenu) { bTunnels = true; Rebuild(); } }
private:
	TWeakObjectPtr<APlayerController> PC;
	TWeakObjectPtr<ANSGrate> Grate;
	FOnClose OnClose;
	TArray<FNSContact::FLine> Queue;
	int32 At = -1;
	TWeakObjectPtr<class UAudioComponent> VoiceComp;
	bool bIntro = false, bMenu = false, bTunnels = false;
	TArray<int32> Menu;
	TArray<FString> TunnelStops;     // stop ids listed (the tunnels page)
	TSet<int32> Known;          // cards you already knew when they started talking
	FString Note;               // "Mental note: ..." when what they said gave you an idea
	TSharedPtr<SBox> Body;
	UNSQuests* Quests() const;
	int32 Contact() const;
	void Say(const TArray<FNSContact::FLine>& Lines);
	void ShowMenu();
	void Rebuild();
	void CatchNotes();
};

/** The pause menu (Dec 31): Resume, Travel (ANSPlayerController::WarpSpots: any night, any floor, set up for a
 *  demo), Quit. Arrows / W S / d-pad / stick to choose, Enter / Space / A to go, Esc / B / Start to go back. */
class SNSPause : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SNSPause) {}
		SLATE_ARGUMENT(TWeakObjectPtr<APlayerController>, PC)
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& G, const FKeyEvent& K) override;
	virtual FNavigationReply OnNavigation(const FGeometry& G, const FNavigationEvent& E) override;
	void ShowTravel();
private:
	TWeakObjectPtr<APlayerController> PC;
	int32 Page = 0, Sel = 0;
	TSharedPtr<SBox> Body;
	void Rebuild();
	int32 Count() const;
	void Move(int32 D);
	void Activate(int32 I);
	void Back();
	TSharedRef<SWidget> Row(int32 I, const FString& Name, const FString& Blurb, bool bBig);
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
