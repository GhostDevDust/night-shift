#include "NSUI.h"
#include "NSMap.h"
#include "NSStory.h"
#include "NSQuests.h"
#include "NSQuestBoard.h"
#include "NSGrate.h"
#include "NSCarry.h"
#include "NSPlayerController.h"
#include "NSVoice.h"
#include "Components/AudioComponent.h"
#include "NSAssets.h"
#include "Widgets/Layout/SWrapBox.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "Fonts/CompositeFont.h"
#include "Misc/Paths.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Input/SButton.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/PlayerController.h"

namespace NSUI
{
	const FLinearColor Ink = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("2B2B35")));
	const FLinearColor Paper = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFF6E8")));
	const FLinearColor Pink = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF7AA2")));
	const FLinearColor Mint = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7ED9C3")));
	const FLinearColor Sun = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFD166")));
	const FLinearColor Sky = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("8EC9FF")));
	const FLinearColor Dim = FLinearColor(0.f, 0.f, 0.f, 0.55f);

	FSlateFontInfo Font(int32 Size, bool bBold)
	{
		return FCoreStyle::GetDefaultFontStyle(bBold ? "Bold" : "Regular", Size);
	}

	const FSlateBrush* Round(const FLinearColor& C, float Radius)
	{
		static TMap<FString, TUniquePtr<FSlateRoundedBoxBrush>> Cache;
		const FString Key = FString::Printf(TEXT("%s|%.1f"), *C.ToString(), Radius);
		if (TUniquePtr<FSlateRoundedBoxBrush>* B = Cache.Find(Key)) return B->Get();
		return Cache.Add(Key, MakeUnique<FSlateRoundedBoxBrush>(C, Radius)).Get();
	}

	static const FSlateBrush* Outline(const FLinearColor& C, float Radius, float Width)
	{
		static TMap<FString, TUniquePtr<FSlateRoundedBoxBrush>> Cache;
		const FString Key = FString::Printf(TEXT("%s|%.1f|%.1f"), *C.ToString(), Radius, Width);
		if (TUniquePtr<FSlateRoundedBoxBrush>* B = Cache.Find(Key)) return B->Get();
		return Cache.Add(Key, MakeUnique<FSlateRoundedBoxBrush>(FLinearColor::Transparent, Radius, C, Width)).Get();
	}

	const FSlateBrush* PhotoBrush(UNSStory* S, int32 Index)
	{
		static TMap<TWeakObjectPtr<UObject>, TSharedPtr<FSlateBrush>> Cache;
		if (!S || !S->Photos.IsValidIndex(Index) || !S->Photos[Index].Image) return Round(Ink, 6.f);
		UTextureRenderTarget2D* RT = S->Photos[Index].Image;
		if (TSharedPtr<FSlateBrush>* B = Cache.Find(RT)) return B->Get();
		TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
		B->SetResourceObject(RT);
		B->ImageSize = FVector2D(512, 512);
		Cache.Add(RT, B);
		return B.Get();
	}

	static const FButtonStyle* ButtonStyle(const FLinearColor& C)
	{
		static TMap<FString, TUniquePtr<FButtonStyle>> Cache;
		const FString Key = C.ToString();
		if (TUniquePtr<FButtonStyle>* B = Cache.Find(Key)) return B->Get();
		FButtonStyle* S = new FButtonStyle();
		S->SetNormal(*Round(C, 12.f));
		S->SetHovered(*Round(C * 1.12f, 12.f));
		S->SetPressed(*Round(C * 0.85f, 12.f));
		S->SetDisabled(*Round(FLinearColor(.6f, .6f, .62f, .6f), 12.f));
		S->SetNormalPadding(FMargin(0));
		S->SetPressedPadding(FMargin(0, 2, 0, 0));
		return Cache.Add(Key, TUniquePtr<FButtonStyle>(S)).Get();
	}

	static TSharedRef<SWidget> Text(const TAttribute<FText>& T, int32 Size, bool bBold = false, FLinearColor C = Ink, bool bWrap = false)
	{
		return SNew(STextBlock).Text(T).Font(Font(Size, bBold)).ColorAndOpacity(FSlateColor(C)).AutoWrapText(bWrap);
	}

	static FText Str(const FString& S) { return FText::FromString(S); }

	FSlateFontInfo HandFont(int32 Size)
	{
		static TSharedPtr<const FCompositeFont> Face;
		static bool bTried = false;
		if (!bTried)
		{
			bTried = true;
			const FString Paths[] = { FPaths::ProjectDir() / TEXT("Art/fonts/Hand.ttf"), TEXT("C:/Windows/Fonts/IndieFlower.ttf"),
			                          TEXT("C:/Windows/Fonts/Inkfree.ttf"), TEXT("C:/Windows/Fonts/segoepr.ttf") };
			for (const FString& P : Paths)
			{
				if (!FPaths::FileExists(P)) continue;
				Face = MakeShared<FCompositeFont>(NAME_None, P, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
				break;
			}
		}
		return Face.IsValid() ? FSlateFontInfo(Face, (float)Size) : Font(Size, true);
	}

	static FLinearColor InkColor(const FString& Name)
	{
		if (Name == TEXT("red")) return FLinearColor::FromSRGBColor(FColor(196, 32, 44));
		if (Name == TEXT("pencil")) return FLinearColor::FromSRGBColor(FColor(70, 70, 78));
		if (Name == TEXT("black")) return FLinearColor::FromSRGBColor(FColor(28, 26, 30));
		return FLinearColor::FromSRGBColor(FColor(30, 48, 140));      // ballpoint blue
	}

	/** A rubber stamp in the corner: it went down the grate. */
	static void Stamp(TSharedRef<SOverlay> O, float Size)
	{
		const FLinearColor C = FLinearColor::FromSRGBColor(FColor(104, 52, 160, 215));
		O->AddSlot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0, 0, 14, 16)
		[
			SNew(SBorder).BorderImage(Outline(C, 6.f, 3.f)).Padding(FMargin(10, 2, 10, 4))
			.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-11.f))))
			.RenderTransformPivot(FVector2D(0.5f, 0.5f))
			[ SNew(STextBlock).Text(Str(TEXT("PASSED DOWN"))).Font(Font(FMath::RoundToInt(Size), true)).ColorAndOpacity(FSlateColor(C)) ]
		];
	}

	TSharedRef<SWidget> NoteCard(const FString& Text, const FString& PaperName, const FString& InkName, bool bPassed)
	{
		const FColor Bg = PaperName == TEXT("white") ? FColor(250, 247, 238) : PaperName == TEXT("pink") ? FColor(255, 214, 224)
		                : PaperName == TEXT("blue") ? FColor(214, 234, 255) : FColor(255, 241, 160);
		const FLinearColor BgL = FLinearColor::FromSRGBColor(Bg);
		TSharedRef<SOverlay> O = SNew(SOverlay) + SOverlay::Slot()[ SNew(SImage).Image(Round(BgL, 0.f)) ];
		// ruled like a legal pad: blue lines, a red margin, a darker strip where it was torn off the pad
		for (int32 Y = 112; Y < 288; Y += 42)
		{
			O->AddSlot().VAlign(VAlign_Top).Padding(0, Y, 0, 0)
			[ SNew(SBox).HeightOverride(2)[ SNew(SImage).Image(Round(FLinearColor::FromSRGBColor(FColor(120, 160, 225, 150)), 0.f)) ] ];
		}
		O->AddSlot().HAlign(HAlign_Left).Padding(46, 0, 0, 0)
		[ SNew(SBox).WidthOverride(2)[ SNew(SImage).Image(Round(FLinearColor::FromSRGBColor(FColor(225, 90, 90, 170)), 0.f)) ] ];
		O->AddSlot().VAlign(VAlign_Top)
		[ SNew(SBox).HeightOverride(9)[ SNew(SImage).Image(Round(BgL * FLinearColor(.86f, .84f, .8f, 1.f), 0.f)) ] ];
		O->AddSlot().Padding(56, 64, 16, 4)
		[
			SNew(STextBlock).Text(Str(Text)).Font(HandFont(34)).ColorAndOpacity(FSlateColor(InkColor(InkName)))
			.AutoWrapText(true).LineHeightPercentage(0.82f)
		];
		if (bPassed) Stamp(O, 17.f);
		return O;
	}

	TSharedRef<SWidget> PrintCard(UNSStory* S, int32 Photo, const FString& Caption, const FString& InkName, bool bPassed)
	{
		TSharedRef<SOverlay> O = SNew(SOverlay)
			+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor::FromSRGBColor(FColor(246, 243, 234)), 0.f)) ]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 24, 0, 0)
			[
				SNew(SBox).WidthOverride(312).HeightOverride(312)
				[ SNew(SImage).Image(PhotoBrush(S, Photo)) ]
			]
			+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(12, 0, 12, 18)
			[
				SNew(STextBlock).Text(Str(Caption)).Font(HandFont(32)).Justification(ETextJustify::Center)
				.ColorAndOpacity(FSlateColor(InkName == TEXT("blue") ? InkColor(TEXT("black")) : InkColor(InkName)))
			];
		if (bPassed) Stamp(O, 16.f);
		return O;
	}
}
using namespace NSUI;

// ============================================================================================ HUD
UNSStory* SNSHud::Story() const { return PC.IsValid() ? UNSStory::Get(PC.Get()) : nullptr; }

/** An end card is up (the bank job's, or night one's): the prompt and the viewfinder get out of its way. */
bool SNSHud::Ending(const UNSStory* S)
{
	return S && (S->EndT > 2.f || (S->Stage == ENSStage::Done && S->DoneT > 4.f));
}
ANSCharacter* SNSHud::Janitor() const { return PC.IsValid() ? Cast<ANSCharacter>(PC->GetPawn()) : nullptr; }

void SNSHud::Construct(const FArguments& Args)
{
	PC = Args._PC;
	auto Vis = [](bool b) { return b ? EVisibility::HitTestInvisible : EVisibility::Collapsed; };

	TSharedRef<SVerticalBox> ToastBox = SNew(SVerticalBox);
	for (int32 i = 0; i < 4; ++i)
	{
		ToastBox->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 3)
		[
			SNew(SBorder)
			.Visibility_Lambda([this, i, Vis] { UNSStory* S = Story(); return Vis(S && S->Toasts.IsValidIndex(i)); })
			.BorderImage(Round(FLinearColor(0.08f, 0.08f, 0.11f, 0.72f), 14.f))
			.Padding(FMargin(18, 7))
			.ColorAndOpacity_Lambda([this, i] { UNSStory* S = Story(); const float A = (S && S->Toasts.IsValidIndex(i)) ? FMath::Clamp(S->Toasts[i].Time * 2.f, 0.f, 1.f) : 0.f; return FLinearColor(1, 1, 1, A); })
			// (ColorAndOpacity only fades the text: the pill fades with it or it lingers empty)
			.BorderBackgroundColor_Lambda([this, i] { UNSStory* S = Story(); const float A = (S && S->Toasts.IsValidIndex(i)) ? FMath::Clamp(S->Toasts[i].Time * 2.f, 0.f, 1.f) : 0.f; return FSlateColor(FLinearColor(1, 1, 1, A)); })
			[
				SNew(STextBlock).Font(Font(15, true))
				.Text_Lambda([this, i] { UNSStory* S = Story(); return (S && S->Toasts.IsValidIndex(i)) ? Str(S->Toasts[i].Text) : FText::GetEmpty(); })
				.ColorAndOpacity_Lambda([this, i] { UNSStory* S = Story(); return FSlateColor((S && S->Toasts.IsValidIndex(i)) ? S->Toasts[i].Color : FLinearColor::White); })
			]
		];
	}

	auto HotSlot = [this, Vis](ENSTool Tool, const FString& Key, const FString& Name) -> TSharedRef<SWidget>
	{
		return SNew(SBorder)
			.Visibility_Lambda([this, Tool, Vis] { UNSStory* S = Story(); return Vis(S && (Tool == ENSTool::None || S->OwnedTools.Contains(Tool))); })
			.BorderImage_Lambda([this, Tool] { UNSStory* S = Story(); return Round(S && S->Equipped == Tool ? Sun : FLinearColor(0.08f, 0.08f, 0.11f, 0.6f), 12.f); })
			.Padding(FMargin(12, 6))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[
					SNew(SBorder).BorderImage(Round(FLinearColor(1, 1, 1, .9f), 6.f)).Padding(FMargin(6, 1))
					[ Text(Str(Key), 11, true, Ink) ]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(STextBlock).Text(Str(Name)).Font(Font(13, true))
					.ColorAndOpacity_Lambda([this, Tool] { UNSStory* S = Story(); return FSlateColor(S && S->Equipped == Tool ? Ink : FLinearColor::White); })
				]
			];
	};

	ChildSlot
	[
		SNew(SOverlay).Visibility(EVisibility::HitTestInvisible)

		// viewfinder when the Polaroid is out
		+ SOverlay::Slot().Padding(FMargin(140, 90))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->Equipped == ENSTool::Polaroid && !Ending(S)); })
			.BorderImage(Outline(FLinearColor(1, 1, 1, .55f), 24.f, 3.f))
		]

		// through the lens: a viewfinder (darker edges, brackets, no flash)
		+ SOverlay::Slot().Padding(FMargin(220, 120))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->ZoomAmt > 0.25f && !Ending(S)); })
			.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FLinearColor(1, 1, 1, S ? FMath::Clamp((S->ZoomAmt - 0.25f) * 2.f, 0.f, 1.f) : 0.f); })
			.BorderImage(Outline(FLinearColor(1, 1, 1, .8f), 6.f, 4.f))
			.HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 14))
			[ Text(Str(TEXT("LENS  ·  NO FLASH  ·  LMB to snap")), 12, true, FLinearColor(1, 1, 1, .85f)) ]
		]
		+ SOverlay::Slot()
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->ZoomAmt > 0.05f && !Ending(S)); })
			.BorderImage(Outline(FLinearColor(0, 0, 0, 1), 0.f, 120.f))
			.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FLinearColor(0.02f, 0.02f, 0.03f, S ? 0.55f * S->ZoomAmt : 0.f); })
		]

		// objective card, and under it a sticky note from the quest board
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(28, 24))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)
			[
			SNew(SBorder).BorderImage(Round(FLinearColor(0.08f, 0.08f, 0.11f, 0.7f), 16.f)).Padding(FMargin(18, 12))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[ SNew(SBox).WidthOverride(10).HeightOverride(10)[ SNew(SImage).Image(Round(Sun, 5.f)) ] ]
					+ SHorizontalBox::Slot().AutoWidth()[ Text(Str(TEXT("NIGHT SHIFT  ·  OBJECTIVE")), 10, true, Sun) ]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
				[
					SNew(STextBlock).Font(Font(17, true)).ColorAndOpacity(FSlateColor(FLinearColor::White)).WrapTextAt(520.f)
					.Text_Lambda([this] { UNSStory* S = Story(); return S ? S->ObjectiveText() : FText::GetEmpty(); })
				]
			]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(6, 10, 0, 0)
			[
				// a PI's notepad: what you've seen him do, in your own writing (Dec 31: no checklist)
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->CaseFile.Num() > 0 && !Ending(S)); })
				.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(222, 196, 140, 235)), 3.f)).Padding(FMargin(14, 8, 18, 10))
				.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(1.f))))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(Str(TEXT("NOTES  ·  CHET STERLING")), 9, true, FLinearColor(0.25f, 0.16f, 0.08f, 0.75f)) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 0)
					[
						SNew(STextBlock).Font(HandFont(18)).ColorAndOpacity(FSlateColor(FLinearColor::FromSRGBColor(FColor(40, 30, 24))))
						.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(FString::Join(S->CaseFile, TEXT("\n"))) : FText::GetEmpty(); })
					]
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(6, 12, 0, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; UNSStory* S = Story(); return Vis(Q && !Q->HudObjective().IsEmpty() && !(S && S->CaseFile.Num() > 0)); })
				.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(255, 236, 140, 240)), 3.f)).Padding(FMargin(16, 8, 18, 10))
				.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-1.5f))))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(Str(TEXT("QUEST BOARD")), 9, true, FLinearColor(0.17f, 0.17f, 0.2f, 0.6f)) ]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(STextBlock).Font(HandFont(19)).ColorAndOpacity(FSlateColor(FLinearColor::FromSRGBColor(FColor(30, 48, 140))))
						.WrapTextAt(380.f)
						.Text_Lambda([this] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; return Q ? Str(Q->HudObjective()) : FText::GetEmpty(); })
					]
				]
			]
		]

		// subtitles: what you overhear
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 58))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; return Vis(Q && Q->SubT > 0.f); })
			.ColorAndOpacity_Lambda([this] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; return FLinearColor(1, 1, 1, Q ? FMath::Clamp(Q->SubT * 3.f, 0.f, 1.f) : 0.f); })
			.BorderImage(Round(FLinearColor(0.03f, 0.03f, 0.05f, 0.78f), 10.f)).Padding(FMargin(16, 7))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
				[
					SNew(STextBlock).Font(Font(15, true)).ColorAndOpacity(FSlateColor(Sun))
					.Text_Lambda([this] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; return Q ? Str(Q->SubWho + TEXT(":")) : FText::GetEmpty(); })
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(STextBlock).Font(Font(16)).ColorAndOpacity(FSlateColor(FLinearColor::White))
					.Text_Lambda([this] { const UNSQuests* Q = PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; return Q ? Str(Q->SubLine) : FText::GetEmpty(); })
				]
			]
		]

		// crosshair
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(8).HeightOverride(8)
			[ SNew(SImage).Image(Round(FLinearColor(1, 1, 1, .85f), 4.f)) ]
		]

		// interact prompt + scrub meter, under the crosshair
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(FMargin(0, 110, 0, 0))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { ANSCharacter* J = Janitor(); return Vis(J && !J->FocusPrompt.IsEmpty() && !Ending(Story())); })
				.BorderImage(Round(FLinearColor(1, 1, 1, .92f), 14.f)).Padding(FMargin(14, 6))
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[ SNew(SBorder).Visibility_Lambda([this] { ANSCharacter* J = Janitor(); return J && J->Focus ? EVisibility::Visible : EVisibility::Collapsed; })
					  .BorderImage(Round(Ink, 7.f)).Padding(FMargin(8, 2))[ Text(Str(TEXT("E")), 12, true, FLinearColor::White) ] ]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[ SNew(STextBlock).Font(Font(14, true)).ColorAndOpacity(FSlateColor(Ink)).Text_Lambda([this] { ANSCharacter* J = Janitor(); return J ? J->FocusPrompt : FText::GetEmpty(); }) ]
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 6)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { ANSCharacter* J = Janitor(); return Vis(J && J->ActionProgress >= 0.f); })
				.BorderImage(Round(FLinearColor(0.08f, 0.08f, 0.11f, 0.7f), 12.f)).Padding(FMargin(12, 6))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[
						SNew(STextBlock).Font(Font(12, true)).ColorAndOpacity(FSlateColor(FLinearColor::White))
						.Text_Lambda([this] { ANSCharacter* J = Janitor(); return J ? J->ActionLabel : FText::GetEmpty(); })
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 5, 0, 0)
					[
						SNew(SBox).WidthOverride(160).HeightOverride(10)
						[
							SNew(SOverlay)
							+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor(1, 1, 1, .2f), 5.f)) ]
							+ SOverlay::Slot().HAlign(HAlign_Left)
							[
								SNew(SBox).HeightOverride(10)
								.WidthOverride_Lambda([this] { ANSCharacter* J = Janitor(); return FOptionalSize(J ? 160.f * FMath::Clamp(J->ActionProgress, 0.f, 1.f) : 0.f); })
								[ SNew(SImage).Image(Round(Mint, 5.f)) ]
							]
						]
					]
				]
			]
		]

		// toasts
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 120))
		[ ToastBox ]

		// hotbar
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 28, 24))
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[ HotSlot(ENSTool::Mop, TEXT("1"), TEXT("Mop")) ]
			+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[ HotSlot(ENSTool::MopDriver, TEXT("1"), TEXT("Mop-Driver")) ]
			+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[ HotSlot(ENSTool::Polaroid, TEXT("2"), TEXT("Polaroid")) ]
			+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[ HotSlot(ENSTool::TapeLight, TEXT("3"), TEXT("Tape Light")) ]
			+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0)[ HotSlot(ENSTool::None, TEXT("4"), TEXT("Hands")) ]
			// the keychain flashlight (Dec 30): not a tool in hand, a light you flick on
			+ SHorizontalBox::Slot().AutoWidth().Padding(12, 0, 4, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->HasKeyRing()); })
				.BorderImage_Lambda([this] { UNSStory* S = Story(); return Round(S && S->bTorchOn ? FLinearColor(1.f, .93f, .7f, 1.f) : FLinearColor(0.08f, 0.08f, 0.11f, 0.6f), 12.f); })
				.Padding(FMargin(12, 6))
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[
						SNew(SBorder).BorderImage(Round(FLinearColor(1, 1, 1, .9f), 6.f)).Padding(FMargin(6, 1))
						[ Text(Str(TEXT("F")), 11, true, Ink) ]
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(STextBlock).Font(Font(13, true))
						.Text_Lambda([this] { UNSStory* S = Story(); return Str(S && S->bTorchOn ? TEXT("Light: ON") : TEXT("Light")); })
						.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FSlateColor(S && S->bTorchOn ? Ink : FLinearColor::White); })
					]
				]
			]
		]

		// photo pop-up: a Polaroid print
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Center).Padding(FMargin(0, 0, 60, 0))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->ShowPhoto >= 0); })
			.RenderTransform_Lambda([this] { UNSStory* S = Story(); const float T = S ? S->ShowPhotoT : 0.f; return FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(4.f)), FVector2D(0, FMath::Max(0.f, 1.f - (4.5f - T) * 3.f) * 300.f)); })
			.BorderImage(Round(FLinearColor(0.98f, 0.97f, 0.94f, 1), 6.f)).Padding(FMargin(14, 14, 14, 44))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SBox).WidthOverride(300).HeightOverride(300)
					[ SNew(SImage).Image_Lambda([this] { UNSStory* S = Story(); return PhotoBrush(S, S ? S->ShowPhoto : -1); }) ]
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 10, 0, 0)
				[
					SNew(STextBlock).Font(Font(14, true)).ColorAndOpacity(FSlateColor(Ink))
					.WrapTextAt(300.f).Justification(ETextJustify::Center)
					.Text_Lambda([this] {
						UNSStory* S = Story();
						if (S && S->Photos.IsValidIndex(S->ShowPhoto) && !S->Photos[S->ShowPhoto].Caption.IsEmpty()) return Str(S->Photos[S->ShowPhoto].Caption);
						return Str(S && S->Photos.IsValidIndex(S->ShowPhoto) && S->Photos[S->ShowPhoto].bAlien ? TEXT("...WHAT is that?!") : TEXT("night shift, aisle 3"));
					})
				]
			]
		]

		// flash
		+ SOverlay::Slot()
		[
			SNew(SImage).Image(Round(FLinearColor::White, 0.f))
			.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); const float F = S ? S->FlashT : 0.f; return FLinearColor(1, 1, 1, F * F); })
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->FlashT > 0.f); })
		]

		// sneaking: RESTRICTED / HIDDEN, and the eye meter (how close the nearest guard is to catching you)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(FMargin(0, 22, 0, 0))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->bTrespass); })
				.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(200, 40, 52, 230)), 8.f)).Padding(FMargin(14, 3))
				[ Text(Str(TEXT("RESTRICTED AREA")), 12, true, FLinearColor::White) ]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->bHiddenNow); })
				.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(30, 120, 100, 230)), 8.f)).Padding(FMargin(14, 3))
				[ Text(Str(TEXT("HIDDEN")), 12, true, FLinearColor::White) ]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && FMath::Max(S->Detect, S->ChaseHeat) > 0.01f); })
				.BorderImage(Round(FLinearColor(0.06f, 0.05f, 0.07f, 0.75f), 10.f)).Padding(FMargin(12, 5))
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
					[
						SNew(STextBlock).Font(Font(18, true))
						.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FSlateColor(S && FMath::Max(S->Detect, S->ChaseHeat) > 0.6f ? FLinearColor(1.f, .3f, .3f) : Sun); })
						.Text_Lambda([this] { UNSStory* S = Story(); return Str(S && FMath::Max(S->Detect, S->ChaseHeat) > 0.6f ? TEXT("!") : TEXT("?")); })
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(SBox).WidthOverride(200).HeightOverride(10)
						[
							SNew(SOverlay)
							+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor(1, 1, 1, .2f), 5.f)) ]
							+ SOverlay::Slot().HAlign(HAlign_Left)
							[
								SNew(SBox).HeightOverride(10)
								.WidthOverride_Lambda([this] { UNSStory* S = Story(); return FOptionalSize(S ? 200.f * FMath::Clamp(FMath::Max(S->Detect, S->ChaseHeat), 0.f, 1.f) : 0.f); })
								[
									SNew(SImage)
									.Image(Round(FLinearColor::White, 5.f))
									.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); const float D = S ? FMath::Max(S->Detect, S->ChaseHeat) : 0.f; return FSlateColor(FMath::Lerp(Sun, FLinearColor(1.f, .2f, .2f), FMath::Clamp((D - 0.3f) / 0.6f, 0.f, 1.f))); })
								]
							]
						]
					]
				]
			]
		]

		// tailing: how far behind him you are, and a warning when he looks round
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(FMargin(0, 84, 0, 0))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && !S->TailText.IsEmpty() && !Ending(S)); })
				.BorderImage(Round(FLinearColor(0.05f, 0.05f, 0.07f, 0.72f), 10.f)).Padding(FMargin(14, 4))
				[
					SNew(STextBlock).Font(Font(13, true))
					.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FSlateColor(S ? S->TailColor : FLinearColor::White); })
					.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->TailText) : FText::GetEmpty(); })
				]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && !S->WatchText.IsEmpty() && !Ending(S)); })
				.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(255, 196, 60, 235)), 10.f)).Padding(FMargin(16, 5))
				.RenderTransform_Lambda([this] { const float T = (float)FPlatformTime::Seconds(); return FSlateRenderTransform(1.f + 0.04f * FMath::Sin(T * 9.f)); })
				.RenderTransformPivot(FVector2D(0.5f, 0.5f))
				[ SNew(STextBlock).Font(Font(16, true)).ColorAndOpacity(FSlateColor(FLinearColor(0.12f, 0.08f, 0.04f))).Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->WatchText) : FText::GetEmpty(); }) ]
			]
			// a chase: RUN! / HIDE! 6 / SEARCHING FOR YOU...
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && !S->ChaseText.IsEmpty() && !Ending(S)); })
				.BorderImage(Round(FLinearColor(0.05f, 0.03f, 0.04f, 0.8f), 12.f)).Padding(FMargin(20, 6))
				.RenderTransform_Lambda([this] { const float T = (float)FPlatformTime::Seconds(); UNSStory* S = Story(); const float H = S ? S->ChaseHeat : 0.f; return FSlateRenderTransform(1.f + (0.03f + 0.07f * H) * FMath::Abs(FMath::Sin(T * (6.f + 6.f * H)))); })
				.RenderTransformPivot(FVector2D(0.5f, 0.5f))
				[
					SNew(STextBlock).Font(Font(24, true))
					.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FSlateColor(S ? S->ChaseColor : FLinearColor::White); })
					.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->ChaseText) : FText::GetEmpty(); })
				]
			]
			// a scene's own chip (the arena: TRIAL IN 12)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
			[
				SNew(SBorder)
				.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && !S->SceneText.IsEmpty() && !Ending(S)); })
				.BorderImage(Round(FLinearColor(0.05f, 0.03f, 0.04f, 0.8f), 12.f)).Padding(FMargin(20, 6))
				.RenderTransform_Lambda([this] { const float T = (float)FPlatformTime::Seconds(); return FSlateRenderTransform(1.f + 0.04f * FMath::Abs(FMath::Sin(T * 5.f))); })
				.RenderTransformPivot(FVector2D(0.5f, 0.5f))
				[
					SNew(STextBlock).Font(Font(22, true))
					.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FSlateColor(S ? S->SceneColor : FLinearColor::White); })
					.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->SceneText) : FText::GetEmpty(); })
				]
			]
		]

		// reading something (ANSClue): the page held up in front of you
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->IsReading() && !Ending(S)); })
			.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(246, 241, 226)), 6.f)).Padding(FMargin(34, 26, 34, 20))
			.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-1.2f))))
			.RenderTransformPivot(FVector2D(0.5f, 0.5f))
			[
				SNew(SBox).WidthOverride(620.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
					[
						SNew(STextBlock).Font(Font(20, true)).ColorAndOpacity(FSlateColor(Ink)).AutoWrapText(true)
						.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->ReadTitle) : FText::GetEmpty(); })
					]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(STextBlock).Font(HandFont(21)).ColorAndOpacity(FSlateColor(FLinearColor::FromSRGBColor(FColor(36, 44, 96)))).AutoWrapText(true)
						.Text_Lambda([this] { UNSStory* S = Story(); return S ? Str(S->ReadBody) : FText::GetEmpty(); })
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 14, 0, 0)
					[ Text(Str(TEXT("E: put it down")), 11, true, FLinearColor(0.35f, 0.33f, 0.3f, 1.f)) ]
				]
			]
		]

		// stamina: how much run is left in you (only while it isn't full)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 22))
		[
			SNew(SVerticalBox)
			.Visibility_Lambda([this, Vis] { ANSCharacter* J = Janitor(); return Vis(J && (J->Stamina < 0.995f || J->IsSprinting()) && !Ending(Story())); })
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(STextBlock).Font(HandFont(20))
				.ColorAndOpacity_Lambda([this] { ANSCharacter* J = Janitor(); return FSlateColor(J && J->bWinded ? FLinearColor(1.f, .5f, .45f) : FLinearColor(1, 1, 1, .85f)); })
				.Text_Lambda([this] { ANSCharacter* J = Janitor(); return Str(J && J->bWinded ? TEXT("*huff* ...*puff*...") : TEXT("run")); })
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 0)
			[
				SNew(SBox).WidthOverride(220).HeightOverride(9)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor(0, 0, 0, .45f), 4.5f)) ]
					+ SOverlay::Slot().HAlign(HAlign_Left)
					[
						SNew(SBox).HeightOverride(9)
						.WidthOverride_Lambda([this] { ANSCharacter* J = Janitor(); return FOptionalSize(J ? 220.f * FMath::Clamp(J->Stamina, 0.f, 1.f) : 0.f); })
						[
							SNew(SImage).Image(Round(FLinearColor::White, 4.5f))
							.ColorAndOpacity_Lambda([this] { ANSCharacter* J = Janitor(); return FSlateColor(J && J->bWinded ? FLinearColor(1.f, .35f, .3f) : J && J->Stamina < 0.3f ? Sun : Mint); })
						]
					]
				]
			]
		]

		// the map: no longer always on screen (Dec 31: the pause menu's Map, or M, holds it up big)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(FMargin(26, 0, 0, 26))
		[
			SNew(SVerticalBox)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(false && S && !S->bBigMap && !Ending(S) && NSMap::HasPage(PC.Get()) && FMath::Max(S->Blackout, S->TravelBlack) < 0.5f); })
			.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-1.6f))))
			.RenderTransformPivot(FVector2D(0.5f, 0.5f))
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SBorder).BorderImage(Round(FLinearColor(0, 0, 0, .35f), 4.f)).Padding(FMargin(0, 0, 4, 4))
				[ SNew(SNSMap).PC(PC).Big(false) ]
			]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right).Padding(0, 2, 8, 0)
			[ SNew(STextBlock).Font(HandFont(16)).ColorAndOpacity(FSlateColor(FLinearColor(1, 1, 1, .7f))).Text(Str(TEXT("M: the map"))) ]
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->bBigMap && !Ending(S) && NSMap::HasPage(PC.Get())); })
			.BorderImage(Round(FLinearColor(0, 0, 0, .45f), 6.f)).Padding(FMargin(0, 0, 8, 8))
			.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(0.8f))))
			.RenderTransformPivot(FVector2D(0.5f, 0.5f))
			[ SNew(SNSMap).PC(PC).Big(true) ]
		]

		// caught: out, walked back, in
		+ SOverlay::Slot()
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && FMath::Max(S->Blackout, S->TravelBlack) > 0.f); })
			.BorderImage(Round(FLinearColor::Black, 0.f))
			.BorderBackgroundColor_Lambda([this] { UNSStory* S = Story(); return FSlateColor(FLinearColor(1, 1, 1, S ? FMath::Max(S->Blackout, S->TravelBlack) : 0.f)); })
			.HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(STextBlock).Font(HandFont(54))
				.ColorAndOpacity_Lambda([this] {
					UNSStory* S = Story();
					if (S && S->TravelBlack > S->Blackout) return FLinearColor(0.6f, 0.9f, 0.55f, S->TravelBlack);
					return FLinearColor(1.f, .35f, .35f, S ? S->Blackout : 0.f);
				})
				.Text_Lambda([this] { UNSStory* S = Story(); return Str(S && S->TravelBlack > S->Blackout ? FString(TEXT("...through the tunnels...")) : S ? S->BlackoutText : FString()); })
			]
		]

		// a job's end card
		+ SOverlay::Slot()
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->EndT > 2.f); })
			.BorderImage(Round(FLinearColor(0.05f, 0.04f, 0.08f, 1.f), 0.f))
			.BorderBackgroundColor_Lambda([this] { UNSStory* S = Story(); return FSlateColor(FLinearColor(1, 1, 1, S ? FMath::Clamp((S->EndT - 2.f) / 2.f, 0.f, 0.92f) : 0.f)); })
			.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FLinearColor(1, 1, 1, S ? FMath::Clamp((S->EndT - 3.f) / 1.5f, 0.f, 1.f) : 0.f); })
			.HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[ SNew(STextBlock).Font(Font(44, true)).ColorAndOpacity(FSlateColor(Sun)).Text_Lambda([this] { UNSStory* S = Story(); return Str(S ? S->EndTitle : FString()); }) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14)
				[ SNew(STextBlock).Font(Font(22, true)).ColorAndOpacity(FSlateColor(Mint)).Text_Lambda([this] { UNSStory* S = Story(); return Str(S ? S->EndLine : FString()); }) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[
					SNew(STextBlock).Font(Font(16, true)).ColorAndOpacity(FSlateColor(FLinearColor(1, 1, 1, .8f)))
					.Text_Lambda([this] { UNSStory* S = Story(); return FText::FromString(FString::Printf(TEXT("%d people have seen it"), S ? S->Followers : 0)); })
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 10)[ Text(Str(TEXT("They're watching. So are we.   -   Night Shift demo")), 15, false, FLinearColor(1, 1, 1, .7f)) ]
			]
		]

		// end card
		+ SOverlay::Slot()
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->Stage == ENSStage::Done && S->DoneT > 4.f); })
			.BorderImage(Round(FLinearColor(0.05f, 0.04f, 0.08f, 1.f), 0.f))
			.BorderBackgroundColor_Lambda([this] { UNSStory* S = Story(); return FSlateColor(FLinearColor(1, 1, 1, S ? FMath::Clamp((S->DoneT - 4.f) / 2.f, 0.f, 0.9f) : 0.f)); })
			.ColorAndOpacity_Lambda([this] { UNSStory* S = Story(); return FLinearColor(1, 1, 1, S ? FMath::Clamp((S->DoneT - 5.f) / 1.5f, 0.f, 1.f) : 0.f); })
			.HAlign(HAlign_Center).VAlign(VAlign_Center)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("END OF NIGHT ONE")), 44, true, Sun) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14)
				[
					SNew(STextBlock).Font(Font(22, true)).ColorAndOpacity(FSlateColor(Mint))
					.Text_Lambda([this] { UNSStory* S = Story(); return FText::FromString(FString::Printf(TEXT("%d people have seen it"), S ? S->Followers : 0)); })
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("They're watching. So are we.   —   Night Shift demo")), 15, false, FLinearColor(1, 1, 1, .7f)) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 22, 0, 0)
				[
					SNew(STextBlock).Font(HandFont(30)).ColorAndOpacity(FSlateColor(Paper))
					.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->DoneT > 8.f); })
					.Text(Str(TEXT("Night two: Unity Savings & Loan...")))
				]
			]
		]
	];
}

// ============================================================================================ laptop
UNSStory* SNSLaptop::Story() const { return PC.IsValid() ? UNSStory::Get(PC.Get()) : nullptr; }

void SNSLaptop::Construct(const FArguments& Args)
{
	PC = Args._PC;
	OnClose = Args._OnClose;
	SAssignNew(Content, SBox);
	SAssignNew(SideBox, SBox).WidthOverride(170);

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()[ SNew(SImage).Image(Round(Dim, 0.f)) ]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(1180).HeightOverride(700)
			[
				// the bezel
				SNew(SBorder).BorderImage(Round(FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("3A3A48"))), 30.f)).Padding(18)
				[
					SNew(SBorder).BorderImage(Round(Paper, 16.f)).Padding(0)
					[
						SNew(SVerticalBox)
						// title bar
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SBorder).BorderImage(Round(Pink, 16.f)).Padding(FMargin(20, 10))
							[
								SNew(SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Text(Str(TEXT("JunkBook OS")), 18, true, FLinearColor::White) ]
								+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(14, 0)[ Text(Str(TEXT("custodian@happyacres  ·  broom closet wi-fi (1 bar)")), 12, false, FLinearColor(1, 1, 1, .85f)) ]
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Text(Str(TEXT("3:12 AM")), 14, true, FLinearColor::White) ]
							]
						]
						+ SVerticalBox::Slot().FillHeight(1.f).Padding(18)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth()[ SideBox.ToSharedRef() ]
							+ SHorizontalBox::Slot().FillWidth(1.f).Padding(18, 0, 0, 0)[ Content.ToSharedRef() ]
						]
					]
				]
			]
		]
	];
	SetTab(Args._Tab >= 0 ? Args._Tab : 0);
}

TSharedRef<SWidget> SNSLaptop::TabButton(int32 Index, const FString& Label)
{
	return SNew(SButton)
		.ButtonStyle(ButtonStyle(Tab == Index ? Sun : FLinearColor(1, 1, 1, 1)))
		.ContentPadding(FMargin(16, 10))
		.OnClicked_Lambda([this, Index] { SetTab(Index); return FReply::Handled(); })
		[
			SNew(STextBlock).Font(Font(16, true)).ColorAndOpacity(FSlateColor(Ink))
			.Text_Lambda([this, Index, Label] {
				UNSStory* S = Story();
				if (Index == 0 && S && S->Unread() > 0) return FText::FromString(FString::Printf(TEXT("%s  (%d)"), *Label, S->Unread()));
				return FText::FromString(Label);
			})
		];
}

void SNSLaptop::SetTab(int32 T)
{
	Tab = T;
	Rebuild();
}

void SNSLaptop::Rebuild()
{
	if (!Content.IsValid()) return;
	TSharedRef<SVerticalBox> Side = SNew(SVerticalBox);
	const TCHAR* Names[] = { TEXT("Inbox"), TEXT("Post"), TEXT("Craft"), TEXT("Gear") };
	for (int32 i = 0; i < 4; ++i) Side->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[ TabButton(i, Names[i]) ];
	Side->AddSlot().FillHeight(1.f)[ SNew(SSpacer) ];
	Side->AddSlot().AutoHeight()
	[
		SNew(SButton).ButtonStyle(ButtonStyle(FLinearColor(.85f, .82f, .78f))).ContentPadding(FMargin(14, 8)).HAlign(HAlign_Center)
		.OnClicked_Lambda([this] { OnClose.ExecuteIfBound(); return FReply::Handled(); })
		[ Text(Str(TEXT("Close  [Esc]")), 13, true, Ink) ]
	];
	SideBox->SetContent(Side);
	switch (Tab)
	{
	case 0: Content->SetContent(BuildInbox()); break;
	case 1: Content->SetContent(BuildPost()); break;
	case 2: Content->SetContent(BuildCraft()); break;
	default: Content->SetContent(BuildGear()); break;
	}
}

FReply SNSLaptop::OnKeyDown(const FGeometry& G, const FKeyEvent& K)
{
	const FKey Key = K.GetKey();
	if (Key == EKeys::Escape || Key == EKeys::Tab || Key == EKeys::E || Key == EKeys::Gamepad_FaceButton_Right)
	{
		OnClose.ExecuteIfBound();
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

TSharedRef<SWidget> SNSLaptop::BuildInbox()
{
	UNSStory* S = Story();
	if (!S || S->Inbox.Num() == 0) return Text(Str(TEXT("No mail.")), 16);
	Mail = FMath::Clamp(Mail, 0, S->Inbox.Num() - 1);
	S->Inbox[Mail].bRead = true;
	if (S->Stage == ENSStage::CheckLaptop) S->SetStage(ENSStage::RockPaper);

	TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	for (int32 i = 0; i < S->Inbox.Num(); ++i)
	{
		const FNSEmail& E = S->Inbox[i];
		const bool bSel = i == Mail;
		List->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
		[
			SNew(SButton).ButtonStyle(ButtonStyle(bSel ? Mint : FLinearColor(1, 1, 1)))
			.ContentPadding(FMargin(12, 8))
			.OnClicked_Lambda([this, i] { Mail = i; Rebuild(); return FReply::Handled(); })
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ Text(Str((E.bRead ? TEXT("") : TEXT("● ")) + E.From), 12, !E.bRead, Ink) ]
				+ SVerticalBox::Slot().AutoHeight()[ Text(Str(E.Subject), 14, true, Ink) ]
			]
		];
	}
	const FNSEmail& E = S->Inbox[Mail];
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(300)[ SNew(SScrollBox) + SScrollBox::Slot()[ List ] ] ]
		+ SHorizontalBox::Slot().FillWidth(1.f).Padding(18, 0, 0, 0)
		[
			SNew(SBorder).BorderImage(Round(FLinearColor::White, 14.f)).Padding(22)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ Text(Str(E.Subject), 22, true, Ink) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 14)[ Text(Str(TEXT("from: ") + E.From), 12, false, FLinearColor(.4f, .4f, .45f)) ]
				+ SVerticalBox::Slot().FillHeight(1.f)[ SNew(SScrollBox) + SScrollBox::Slot()[ Text(Str(E.Body), 15, false, Ink, true) ] ]
			]
		];
}

TSharedRef<SWidget> SNSLaptop::BuildPost()
{
	UNSStory* S = Story();
	TSharedRef<SVerticalBox> Feed = SNew(SVerticalBox);
	Feed->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
	[
		SNew(SBorder).BorderImage(Round(Ink, 12.f)).Padding(FMargin(14, 10))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ Text(Str(TEXT("THE UNDERGROUND")), 16, true, Sun) ]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(STextBlock).Font(Font(13, true)).ColorAndOpacity(FSlateColor(Mint))
				.Text_Lambda([this] { UNSStory* S2 = Story(); return FText::FromString(FString::Printf(TEXT("%d followers"), S2 ? S2->Followers : 0)); })
			]
		]
	];
	if (S)
	{
		for (int32 i = 0; i < S->Posts.Num(); ++i)
		{
			const FNSPost& P = S->Posts[i];
			Feed->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
			[
				SNew(SBorder).BorderImage(Round(FLinearColor::White, 12.f)).Padding(8)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(64).HeightOverride(64)[ SNew(SImage).Image(PhotoBrush(S, P.Photo)) ] ]
					+ SHorizontalBox::Slot().FillWidth(1.f).Padding(10, 0, 0, 0).VAlign(VAlign_Center)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight()[ Text(Str(P.Caption), 12, true, Ink, true) ]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
						[
							SNew(STextBlock).Font(Font(11)).ColorAndOpacity(FSlateColor(Pink))
							.Text_Lambda([this, i] { UNSStory* S2 = Story(); return FText::FromString(FString::Printf(TEXT("♥ %d   ·   shared by anon"), S2 && S2->Posts.IsValidIndex(i) ? S2->Posts[i].Likes : 0)); })
						]
					]
				]
			];
		}
	}

	TSharedRef<SWidget> Left = SNullWidget::NullWidget;
	if (!S || S->Photos.Num() == 0)
	{
		Left = SNew(SBorder).BorderImage(Round(FLinearColor::White, 14.f)).Padding(24).HAlign(HAlign_Center).VAlign(VAlign_Center)
			[ Text(Str(TEXT("No photos yet.\nYou'll need a camera.")), 18, true, FLinearColor(.5f, .5f, .55f), true) ];
	}
	else
	{
		if (!S->Photos.IsValidIndex(SelPhoto)) SelPhoto = S->Photos.Num() - 1;
		TSharedRef<SScrollBox> Strip = SNew(SScrollBox).Orientation(Orient_Horizontal);
		for (int32 i = S->Photos.Num() - 1; i >= 0; --i)
		{
			Strip->AddSlot().Padding(0, 0, 8, 0)
			[
				SNew(SButton).ButtonStyle(ButtonStyle(i == SelPhoto ? Sun : FLinearColor::White)).ContentPadding(5)
				.OnClicked_Lambda([this, i] { SelPhoto = i; SelCaption = 0; Rebuild(); return FReply::Handled(); })
				[ SNew(SBox).WidthOverride(70).HeightOverride(70)[ SNew(SImage).Image(PhotoBrush(S, i)) ] ]
			];
		}
		const FNSPhoto& Ph = S->Photos[SelPhoto];
		const TArray<FString> Caps = UNSStory::Captions(Ph.bAlien);
		TSharedRef<SVerticalBox> CapBox = SNew(SVerticalBox);
		for (int32 c = 0; c < Caps.Num(); ++c)
		{
			CapBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SButton).ButtonStyle(ButtonStyle(c == SelCaption ? Mint : FLinearColor(1, 1, 1))).ContentPadding(FMargin(10, 6))
				.OnClicked_Lambda([this, c] { SelCaption = c; Rebuild(); return FReply::Handled(); })
				[ Text(Str(Caps[c]), 13, c == SelCaption, Ink, true) ]
			];
		}
		Left = SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(86)[ Strip ] ]
			+ SVerticalBox::Slot().FillHeight(1.f).Padding(0, 10, 0, 0)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth()
				[
					SNew(SBorder).BorderImage(Round(FLinearColor(0.98f, 0.97f, 0.94f), 6.f)).Padding(FMargin(10, 10, 10, 30))
					[ SNew(SBox).WidthOverride(250).HeightOverride(250)[ SNew(SImage).Image(PhotoBrush(S, SelPhoto)) ] ]
				]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(14, 0, 0, 0)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)[ Text(Str(TEXT("Caption")), 14, true, Ink) ]
					+ SVerticalBox::Slot().AutoHeight()[ CapBox ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
					[
						SNew(SButton).ButtonStyle(ButtonStyle(Pink)).ContentPadding(FMargin(18, 10)).HAlign(HAlign_Center)
						.IsEnabled(!Ph.bPosted)
						.OnClicked_Lambda([this, Caps] { UNSStory* S2 = Story(); if (S2) S2->Post(SelPhoto, Caps[SelCaption]); Rebuild(); return FReply::Handled(); })
						[ Text(Str(Ph.bPosted ? TEXT("Posted") : TEXT("Post anonymously")), 15, true, FLinearColor::White) ]
					]
				]
			];
	}
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1.f)[ Left ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(16, 0, 0, 0)[ SNew(SBox).WidthOverride(290)[ SNew(SScrollBox) + SScrollBox::Slot()[ Feed ] ] ];
}

TSharedRef<SWidget> SNSLaptop::BuildCraft()
{
	UNSStory* S = Story();
	TSharedRef<SVerticalBox> Inv = SNew(SVerticalBox);
	Inv->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[ Text(Str(TEXT("Your stuff")), 16, true, Ink) ];
	bool bAny = false;
	if (S)
	{
		for (const TPair<FName, int32>& It : S->Items)
		{
			if (It.Value <= 0) continue;
			bAny = true;
			Inv->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SBorder).BorderImage(Round(FLinearColor::White, 10.f)).Padding(FMargin(12, 8))
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.f)[ Text(UNSStory::ItemName(It.Key), 14, true, Ink) ]
					+ SHorizontalBox::Slot().AutoWidth()[ Text(Str(FString::Printf(TEXT("x%d"), It.Value)), 14, false, FLinearColor(.4f, .4f, .45f)) ]
				]
			];
		}
	}
	if (!bAny) Inv->AddSlot().AutoHeight()[ Text(Str(TEXT("Empty pockets.")), 13, false, FLinearColor(.5f, .5f, .55f)) ];

	TSharedRef<SVerticalBox> Rec = SNew(SVerticalBox);
	Rec->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[ Text(Str(TEXT("Workbench")), 16, true, Ink) ];
	if (S)
	{
		for (int32 r = 0; r < S->Recipes.Num(); ++r)
		{
			const UNSStory::FRecipe& R = S->Recipes[r];
			TSharedRef<SHorizontalBox> Ins = SNew(SHorizontalBox);
			for (const FName& In : R.In)
			{
				const int32* N = S->Items.Find(In);
				const bool bHave = N && *N > 0;
				Ins->AddSlot().AutoWidth().Padding(0, 0, 6, 0)
				[
					SNew(SBorder).BorderImage(Round(bHave ? Mint : FLinearColor(.92f, .88f, .86f), 8.f)).Padding(FMargin(8, 3))
					[ Text(FText::FromString((bHave ? TEXT("✓ ") : TEXT("")) + UNSStory::ItemName(In).ToString()), 12, true, Ink) ]
				];
			}
			if (R.NeedTool != ENSTool::None)
			{
				const bool bHaveTool = S->OwnedTools.Contains(R.NeedTool);
				Ins->InsertSlot(0).AutoWidth().Padding(0, 0, 6, 0)
				[
					SNew(SBorder).BorderImage(Round(bHaveTool ? Sky : FLinearColor(.92f, .88f, .86f), 8.f)).Padding(FMargin(8, 3))
					[ Text(FText::FromString(FString(bHaveTool ? TEXT("✓ ") : TEXT("needs ")) + UNSStory::ToolName(R.NeedTool).ToString()), 12, true, Ink) ]
				];
			}
			const bool bOwnedAlready = R.Tool != ENSTool::None && S->OwnedTools.Contains(R.Tool);
			const bool bCan = S->CanCraft(r);
			Rec->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(SBorder).BorderImage(Round(FLinearColor::White, 14.f)).Padding(14)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(UNSStory::ItemName(R.Out), 18, true, Ink) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 8)[ Text(Str(R.Blurb), 12, false, FLinearColor(.35f, .35f, .4f), true) ]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[ Ins ]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SButton).ButtonStyle(ButtonStyle(Pink)).ContentPadding(FMargin(16, 6)).IsEnabled(bCan)
							.OnClicked_Lambda([this, r] { if (UNSStory* S2 = Story()) S2->Craft(r); Rebuild(); return FReply::Handled(); })
							[ Text(Str(bOwnedAlready ? TEXT("Made") : TEXT("Craft")), 14, true, FLinearColor::White) ]
						]
					]
				]
			];
		}
	}
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[ SNew(SBox).WidthOverride(280)[ SNew(SScrollBox) + SScrollBox::Slot()[ Inv ] ] ]
		+ SHorizontalBox::Slot().FillWidth(1.f).Padding(18, 0, 0, 0)[ SNew(SScrollBox) + SScrollBox::Slot()[ Rec ] ];
}

TSharedRef<SWidget> SNSLaptop::BuildGear()
{
	UNSStory* S = Story();
	struct FG { ENSTool Tool; const TCHAR* Name; const TCHAR* Key; const TCHAR* Blurb; };
	const FG Gear[] = {
		{ ENSTool::Mop, TEXT("Mop"), TEXT("1"), TEXT("Your oldest friend. Hold LMB near a mess.") },
		{ ENSTool::MopDriver, TEXT("Mop-Driver"), TEXT("1"), TEXT("Mop + screwdriver + tape. Still mops; hold LMB on screws way up high.") },
		{ ENSTool::Polaroid, TEXT("Polaroid"), TEXT("2"), TEXT("Taped together. LMB to snap. The lens sees through things.") },
		{ ENSTool::TapeLight, TEXT("Tape Light"), TEXT("3"), TEXT("A flashlight in hand. LMB sticks it to a wall or floor; people come look. E to peel it back off.") },
		{ ENSTool::None, TEXT("Empty hands"), TEXT("4"), TEXT("Look innocent.") },
	};
	TSharedRef<SVerticalBox> Box = SNew(SVerticalBox);
	Box->AddSlot().AutoHeight().Padding(0, 0, 0, 10)[ Text(Str(TEXT("Equip")), 16, true, Ink) ];
	for (const FG& G : Gear)
	{
		const bool bOwned = G.Tool == ENSTool::None || (S && S->OwnedTools.Contains(G.Tool));
		const bool bOn = S && S->Equipped == G.Tool;
		const ENSTool Tool = G.Tool;
		Box->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
		[
			SNew(SButton).ButtonStyle(ButtonStyle(bOn ? Sun : FLinearColor::White)).ContentPadding(FMargin(16, 12)).IsEnabled(bOwned)
			.OnClicked_Lambda([this, Tool] { if (UNSStory* S2 = Story()) S2->Equip(Tool); Rebuild(); return FReply::Handled(); })
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
				[ SNew(SBorder).BorderImage(Round(Ink, 8.f)).Padding(FMargin(10, 4))[ Text(Str(G.Key), 14, true, FLinearColor::White) ] ]
				+ SHorizontalBox::Slot().FillWidth(1.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(Str(FString(G.Name) + (bOwned ? TEXT("") : TEXT("   (locked)"))), 17, true, Ink) ]
					+ SVerticalBox::Slot().AutoHeight()[ Text(Str(G.Blurb), 12, false, FLinearColor(.35f, .35f, .4f), true) ]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Text(Str(bOn ? TEXT("EQUIPPED") : TEXT("")), 12, true, Ink) ]
			]
		];
	}
	return SNew(SScrollBox) + SScrollBox::Slot()[ Box ];
}

// ============================================================================================ pause menu (Dec 31)
static ANSPlayerController* PausePC(const TWeakObjectPtr<APlayerController>& PC) { return Cast<ANSPlayerController>(PC.Get()); }

void SNSPause::Construct(const FArguments& Args)
{
	PC = Args._PC;
	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor(0, 0, 0, .6f), 0.f)) ]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder).BorderImage(Round(Paper, 26.f)).Padding(FMargin(40, 26, 40, 22))
			[
				SAssignNew(Body, SBox)
			]
		]
	];
	Rebuild();
}

void SNSPause::ShowTravel()
{
	Page = 1;
	Sel = 0;
	Rebuild();
}

int32 SNSPause::Count() const
{
	return Page == 0 ? 4 : ANSPlayerController::WarpSpots().Num() + 1;     // (+ Back)
}

TSharedRef<SWidget> SNSPause::Row(int32 I, const FString& Name, const FString& Blurb, bool bBig)
{
	static const FLinearColor Clear(1, 1, 1, 0);
	TSharedRef<SHorizontalBox> Line = SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).MinDesiredWidth(bBig ? 320.f : 290.f)[ Text(Str(Name), bBig ? 22 : 16, true, Ink) ]
		];
	if (!Blurb.IsEmpty())
	{
		Line->AddSlot().FillWidth(1.f).VAlign(VAlign_Center).Padding(12, 0, 0, 0)
		[
			Text(Str(Blurb), 13, false, FLinearColor(.25f, .25f, .3f))
		];
	}
	return SNew(SButton).ButtonStyle(ButtonStyle(Clear)).ContentPadding(FMargin(0))
		.OnHovered_Lambda([this, I] { Sel = I; })
		.OnClicked_Lambda([this, I] { Activate(I); return FReply::Handled(); })
		[
			SNew(SBorder).Padding(bBig ? FMargin(22, 12) : FMargin(16, 6))
			.BorderImage_Lambda([this, I] { return Round(Sel == I ? Sun : FLinearColor(1, 1, 1, .7f), 10.f); })
			[
				Line
			]
		];
}

void SNSPause::Rebuild()
{
	if (!Body.IsValid()) return;
	TSharedRef<SVerticalBox> Box = SNew(SVerticalBox);
	if (Page == 0)
	{
		Box->AddSlot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("PAUSED")), 36, true, Pink) ];
		Box->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 18)[ Text(Str(TEXT("Night Shift")), 14, false, Ink) ];
		Box->AddSlot().AutoHeight().Padding(0, 4)[ Row(0, TEXT("Resume"), FString(), true) ];
		Box->AddSlot().AutoHeight().Padding(0, 4)[ Row(1, TEXT("Map"), TEXT("where you are, where to go"), true) ];
		Box->AddSlot().AutoHeight().Padding(0, 4)[ Row(2, TEXT("Travel..."), TEXT("any night, any floor"), true) ];
		Box->AddSlot().AutoHeight().Padding(0, 4)[ Row(3, TEXT("Quit the game"), FString(), true) ];
	}
	else
	{
		Box->AddSlot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("TRAVEL")), 30, true, Pink) ];
		Box->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 8)
		[
			Text(Str(TEXT("Everything you've done comes with you (quests, items, what's cleaned)")), 13, false, Ink)
		];
		const TArray<FNSWarpSpot>& Spots = ANSPlayerController::WarpSpots();
		FString Group;
		for (int32 i = 0; i < Spots.Num(); ++i)
		{
			if (Spots[i].Group != Group)
			{
				Group = Spots[i].Group;
				Box->AddSlot().AutoHeight().Padding(4, 10, 0, 3)[ Text(Str(Group), 12, true, Pink) ];
			}
			Box->AddSlot().AutoHeight().Padding(0, 1)[ Row(i, Spots[i].Name, Spots[i].Blurb, false) ];
		}
		Box->AddSlot().AutoHeight().Padding(0, 12, 0, 0)[ Row(Spots.Num(), TEXT("Back"), FString(), false) ];
	}
	Box->AddSlot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14, 0, 0)
	[
		Text(Str(TEXT("Arrows / W S / d-pad: choose     Enter / A: go     Esc / B: back")), 11, false, FLinearColor(.4f, .4f, .45f))
	];
	Body->SetContent(Box);
}

void SNSPause::Move(int32 D)
{
	Sel = (Sel + D + Count()) % Count();
	if (ANSPlayerController* P = PausePC(PC)) NS::Play2D(P, TEXT("S_Click"), 0.25f, 1.2f);
}

void SNSPause::Activate(int32 I)
{
	ANSPlayerController* P = PausePC(PC);
	if (!P) return;
	if (Page == 0)
	{
		if (I == 0) P->ClosePause();
		else if (I == 1) { P->ClosePause(); if (UNSStory* S = UNSStory::Get(P)) S->bBigMap = true; }
		else if (I == 2) ShowTravel();
		else P->ConsoleCommand(TEXT("quit"));
		return;
	}
	if (I >= ANSPlayerController::WarpSpots().Num()) { Back(); return; }
	P->WarpTo(I);
}

void SNSPause::Back()
{
	if (Page == 1) { Page = 0; Sel = 2; Rebuild(); return; }
	if (ANSPlayerController* P = PausePC(PC)) P->ClosePause();
}

FReply SNSPause::OnKeyDown(const FGeometry& G, const FKeyEvent& K)
{
	const FKey Key = K.GetKey();
	if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right || Key == EKeys::Gamepad_Special_Right || Key == EKeys::P || Key == EKeys::BackSpace)
	{
		if ((Key == EKeys::Gamepad_Special_Right || Key == EKeys::P) && Page == 1) { if (ANSPlayerController* P = PausePC(PC)) P->ClosePause(); return FReply::Handled(); }
		Back();
		return FReply::Handled();
	}
	if (Key == EKeys::Enter || Key == EKeys::SpaceBar || Key == EKeys::E || Key == EKeys::Gamepad_FaceButton_Bottom) { Activate(Sel); return FReply::Handled(); }
	if (Key == EKeys::W) { Move(-1); return FReply::Handled(); }
	if (Key == EKeys::S) { Move(1); return FReply::Handled(); }
	return FReply::Unhandled();
}

FNavigationReply SNSPause::OnNavigation(const FGeometry& G, const FNavigationEvent& E)
{
	// arrows, the d-pad and the stick all come through here
	const EUINavigation N = E.GetNavigationType();
	if (N == EUINavigation::Up || N == EUINavigation::Previous) Move(-1);
	else if (N == EUINavigation::Down || N == EUINavigation::Next) Move(1);
	return FNavigationReply::Stop();
}

// ============================================================================================ rock, paper, scissors
static const TCHAR* HandName[] = { TEXT("ROCK"), TEXT("PAPER"), TEXT("SCISSORS") };
static const TCHAR* HandKey[] = { TEXT("1"), TEXT("2"), TEXT("3") };

void SNSRps::Construct(const FArguments& Args)
{
	OnDone = Args._OnDone;
	auto Vis = [](bool b) { return b ? EVisibility::Visible : EVisibility::Collapsed; };
	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()[ SNew(SImage).Image(Round(FLinearColor(0, 0, 0, .45f), 0.f)) ]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder).BorderImage(Round(Paper, 26.f)).Padding(FMargin(40, 28))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("WHO MOPS?")), 34, true, Pink) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 6, 0, 22)
				[ Text(Str(TEXT("Gus: \"Rock, paper, scissors. Loser mops, winner walks the cow.\"")), 15, false, Ink) ]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[
					SNew(SHorizontalBox).Visibility_Lambda([this, Vis] { return Vis(Mine == -1); })
					+ SHorizontalBox::Slot().AutoWidth().Padding(10, 0)[ HandButton(0) ]
					+ SHorizontalBox::Slot().AutoWidth().Padding(10, 0)[ HandButton(1) ]
					+ SHorizontalBox::Slot().AutoWidth().Padding(10, 0)[ HandButton(2) ]
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[
					SNew(SVerticalBox).Visibility_Lambda([this, Vis] { return Vis(Mine >= 0 || Mine == -2); })
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[
						SNew(STextBlock).Font(Font(26, true)).ColorAndOpacity(FSlateColor(Ink))
						.Text_Lambda([this] {
							if (Mine < 0) return FText::GetEmpty();
							if (RevealT < 1.2f)
							{
								static const TCHAR* Count[] = { TEXT("Rock..."), TEXT("Paper..."), TEXT("Scissors...") };
								return Str(Count[FMath::Clamp((int32)(RevealT / 0.4f), 0, 2)]);
							}
							return FText::FromString(FString::Printf(TEXT("You: %s    vs    Gus: %s"), HandName[Mine], HandName[His]));
						})
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 14, 0, 0)
					[
						SNew(STextBlock).Font(Font(20, true)).ColorAndOpacity(FSlateColor(Pink))
						.Text_Lambda([this] {
							if (Mine < 0 || RevealT < 1.2f) return FText::GetEmpty();
							static const TCHAR* Why[] = { TEXT("Paper covers rock."), TEXT("Scissors cut paper."), TEXT("Rock smashes scissors.") };
							return FText::FromString(FString::Printf(TEXT("%s  You lose. Mop duty."), Why[Mine]));
						})
					]
				]
			]
		]
	];
}

TSharedRef<SWidget> SNSRps::HandButton(int32 Hand)
{
	return SNew(SButton).ButtonStyle(ButtonStyle(Hand == 0 ? Sun : Hand == 1 ? Mint : Sky)).ContentPadding(FMargin(26, 16))
		.OnClicked_Lambda([this, Hand] { Pick(Hand); return FReply::Handled(); })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(HandName[Hand]), 22, true, Ink) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 4, 0, 0)[ Text(Str(FString(TEXT("key ")) + HandKey[Hand]), 11, false, Ink) ]
		];
}

void SNSRps::Pick(int32 Hand)
{
	if (Mine >= 0) return;
	Mine = FMath::Clamp(Hand, 0, 2);
	His = (Mine + 1) % 3;            // Gus always has the answer
	RevealT = 0.f;
}

FReply SNSRps::OnKeyDown(const FGeometry& G, const FKeyEvent& K)
{
	const FKey Key = K.GetKey();
	if (Key == EKeys::One) { Pick(0); return FReply::Handled(); }
	if (Key == EKeys::Two) { Pick(1); return FReply::Handled(); }
	if (Key == EKeys::Three) { Pick(2); return FReply::Handled(); }
	return FReply::Unhandled();
}

void SNSRps::Tick(const FGeometry& G, const double Now, const float Dt)
{
	SCompoundWidget::Tick(G, Now, Dt);
	if (Mine < 0) return;
	RevealT += Dt;
	if (RevealT > 4.2f)
	{
		Mine = -2;     // done; don't fire twice
		OnDone.ExecuteIfBound();
	}
}

// ============================================================================================ quest board
UNSQuests* SNSBoard::Quests() const { return PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; }

int32 SNSBoard::Shown() const
{
	if (!Board.IsValid() || Board->IsBusy()) return INDEX_NONE;
	return Board->Selected != INDEX_NONE ? Board->Selected : Board->Hovered;
}

void SNSBoard::Construct(const FArguments& Args)
{
	PC = Args._PC;
	Board = Args._Board;
	OnClose = Args._OnClose;
	SAssignNew(QuestList, SVerticalBox);
	auto Vis = [](bool b) { return b ? EVisibility::HitTestInvisible : EVisibility::Collapsed; };
	auto Card = [this]() -> const FNSCard* { UNSQuests* Q = Quests(); const int32 I = Shown(); return Q && Q->Cards.IsValidIndex(I) ? &Q->Cards[I] : nullptr; };
	auto Key = [](const TCHAR* K, const TCHAR* What) -> TSharedRef<SWidget> {
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(14, 0, 6, 0)
			[ SNew(SBorder).BorderImage(Round(FLinearColor(1, 1, 1, .92f), 6.f)).Padding(FMargin(7, 1))[ Text(Str(K), 11, true, Ink) ] ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Text(Str(What), 13, true, FLinearColor::White) ];
	};

	ChildSlot
	[
		SNew(SOverlay)

		// your questlines, top left
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(28, 24))
		[
			SNew(SBorder).Visibility(EVisibility::HitTestInvisible)
			.BorderImage(Round(FLinearColor(0.06f, 0.05f, 0.07f, 0.74f), 16.f)).Padding(FMargin(18, 12, 22, 14))
			[
				SNew(SBox).MaxDesiredWidth(380.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Text(Str(TEXT("QUEST BOARD")), 10, true, Sun) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[ QuestList.ToSharedRef() ]
				]
			]
		]

		// NEW QUEST / SOLVED, on a strip of red tape
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(FMargin(0, 40, 0, 0))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSQuests* Q = Quests(); return Vis(Q && Q->BannerT > 0.f); })
			.ColorAndOpacity_Lambda([this] { UNSQuests* Q = Quests(); return FLinearColor(1, 1, 1, Q ? FMath::Clamp(Q->BannerT * 2.f, 0.f, 1.f) : 0.f); })
			.RenderTransform(FSlateRenderTransform(FQuat2D(FMath::DegreesToRadians(-2.f))))
			.BorderImage(Round(FLinearColor::FromSRGBColor(FColor(214, 38, 61)), 4.f)).Padding(FMargin(26, 4, 26, 8))
			[
				SNew(STextBlock).Font(HandFont(38)).ColorAndOpacity(FSlateColor(FLinearColor::White))
				.Text_Lambda([this] { UNSQuests* Q = Quests(); return Q ? Str(Q->Banner) : FText::GetEmpty(); })
			]
		]

		// a blank board
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { UNSQuests* Q = Quests(); return Vis(Board.IsValid() && !Board->IsBusy() && Board->PinnedCards().Num() == 0 && Q && Q->NumPending() == 0); })
			.BorderImage(Round(FLinearColor(0.06f, 0.05f, 0.07f, 0.6f), 16.f)).Padding(FMargin(28, 14))
			[
				SNew(STextBlock).Font(HandFont(30)).Justification(ETextJustify::Center).ColorAndOpacity(FSlateColor(Paper))
				.Text(Str(TEXT("Nothing up here yet.\nKeep your ears open out on the floor.")))
			]
		]

		// the card you're looking at
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 64))
		[
			SNew(SBorder)
			.Visibility_Lambda([Card, Vis] { return Vis(Card() != nullptr); })
			.BorderImage(Round(Paper, 14.f)).Padding(FMargin(22, 12, 22, 14))
			[
				SNew(SBox).WidthOverride(720.f)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
						[
							SNew(STextBlock).Font(HandFont(28)).ColorAndOpacity(FSlateColor(FLinearColor::FromSRGBColor(FColor(30, 48, 140))))
							.Text_Lambda([Card] { const FNSCard* C = Card(); return C ? Str(C->bPhoto ? FString::Printf(TEXT("Photo:  %s"), *C->Text) : C->Text) : FText::GetEmpty(); })
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(STextBlock).Font(Font(11, true)).ColorAndOpacity(FSlateColor(FLinearColor(0.17f, 0.17f, 0.2f, 0.55f)))
							.Text_Lambda([this, Card] {
								const FNSCard* C = Card();
								UNSQuests* Q = Quests();
								const int32 I = C && Q ? Q->FindQuest(C->Quest) : INDEX_NONE;
								return Q && Q->Quests.IsValidIndex(I) ? Str(Q->Quests[I].Title.ToUpper()) : FText::GetEmpty();
							})
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
					[
						SNew(STextBlock).Font(Font(15)).ColorAndOpacity(FSlateColor(Ink)).AutoWrapText(true)
						.Text_Lambda([Card] { const FNSCard* C = Card(); return C ? Str(C->Detail) : FText::GetEmpty(); })
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
					[
						SNew(STextBlock).Font(Font(12, true)).ColorAndOpacity(FSlateColor(FLinearColor::FromSRGBColor(FColor(104, 52, 160))))
						.Visibility_Lambda([Card] { const FNSCard* C = Card(); return C && C->bPassed ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
						.Text(Str(TEXT("Passed down the grate to the Underground.")))
					]
				]
			]
		]

		// what the janitor's busy with
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 0, 30))
		[
			SNew(SBorder)
			.Visibility_Lambda([this, Vis] { return Vis(Board.IsValid() && !Board->Status().IsEmpty()); })
			.BorderImage(Round(FLinearColor(0.06f, 0.05f, 0.07f, 0.74f), 12.f)).Padding(FMargin(16, 7))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(STextBlock).Font(HandFont(22)).ColorAndOpacity(FSlateColor(Paper))
					.Text_Lambda([this] { return Board.IsValid() ? Str(Board->Status()) : FText::GetEmpty(); })
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Key(TEXT("Space"), TEXT("hurry up")) ]
			]
		]

		// keys
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(FMargin(0, 0, 28, 24))
		[
			SNew(SBorder).Visibility(EVisibility::HitTestInvisible)
			.BorderImage(Round(FLinearColor(0.06f, 0.05f, 0.07f, 0.6f), 12.f)).Padding(FMargin(4, 7, 14, 7))
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth()[ Key(TEXT("Click / A D"), TEXT("look closer")) ]
				+ SHorizontalBox::Slot().AutoWidth()[ Key(TEXT("Esc"), TEXT("hang the painting back")) ]
			]
		]
	];
	RebuildList();
}

void SNSBoard::RebuildList()
{
	UNSQuests* Q = Quests();
	if (!QuestList.IsValid()) return;
	QuestList->ClearChildren();
	int32 N = 0;
	for (int32 i = 0; Q && i < Q->Quests.Num(); ++i)
	{
		const FNSQuestLine& L = Q->Quests[i];
		if (!L.bOnBoard) continue;
		++N;
		const FString Step = L.bSolved ? FString::Printf(TEXT("SOLVED.  %s"), *L.Solved) : Q->StepText(i);
		QuestList->AddSlot().AutoHeight().Padding(0, 6, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[ SNew(STextBlock).Font(HandFont(26)).ColorAndOpacity(FSlateColor(L.bSolved ? Mint : Paper)).Text(Str(L.Title)) ]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(STextBlock).Font(Font(13, L.bSolved)).ColorAndOpacity(FSlateColor(L.bSolved ? Mint : FLinearColor(1, 1, 1, .8f)))
				.WrapTextAt(330.f).Text(Str(Step.IsEmpty() ? FString(TEXT("Put it all together on the board.")) : Step))
			]
		];
	}
	if (N == 0) QuestList->AddSlot().AutoHeight().Padding(0, 6, 0, 0)[ Text(Str(TEXT("No leads yet.")), 14, false, FLinearColor(1, 1, 1, .7f)) ];
}

void SNSBoard::Tick(const FGeometry& G, const double Now, const float Dt)
{
	SCompoundWidget::Tick(G, Now, Dt);
	UNSQuests* Q = Quests();
	FString Sig;
	for (int32 i = 0; Q && i < Q->Quests.Num(); ++i)
	{
		Sig += FString::Printf(TEXT("%d%d%d|%s;"), Q->Quests[i].bOnBoard, Q->Quests[i].bSolved, i, *Q->StepText(i));
	}
	if (Sig != ListSig) { ListSig = Sig; RebuildList(); }
}

FVector2D SNSBoard::Pixel(const FGeometry& G, const FPointerEvent& E) const
{
	const FVector2D Local = G.AbsoluteToLocal(E.GetScreenSpacePosition());
	const FVector2D Size = G.GetLocalSize();
	int32 VX = 0, VY = 0;
	if (PC.IsValid()) PC->GetViewportSize(VX, VY);
	return (Size.X > 0.f && Size.Y > 0.f && VX > 0) ? Local / Size * FVector2D(VX, VY) : Local;
}

FReply SNSBoard::OnMouseMove(const FGeometry& G, const FPointerEvent& E)
{
	if (Board.IsValid()) Board->HoverAt(Pixel(G, E));
	return FReply::Handled();
}

FReply SNSBoard::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (!Board.IsValid()) return FReply::Handled();
	if (E.GetEffectingButton() == EKeys::RightMouseButton) Board->Select(INDEX_NONE);
	else if (Board->IsBusy()) Board->SkipAhead();
	else Board->ClickAt(Pixel(G, E));
	return FReply::Handled();
}

FReply SNSBoard::OnKeyDown(const FGeometry& G, const FKeyEvent& K)
{
	const FKey Key = K.GetKey();
	if (Key == EKeys::Escape || Key == EKeys::Tab || Key == EKeys::E || Key == EKeys::Gamepad_FaceButton_Right)
	{
		OnClose.ExecuteIfBound();
		return FReply::Handled();
	}
	if (!Board.IsValid()) return FReply::Unhandled();
	if (Key == EKeys::SpaceBar || Key == EKeys::Enter || Key == EKeys::Gamepad_FaceButton_Bottom)
	{
		if (Board->IsBusy()) Board->SkipAhead();
		return FReply::Handled();
	}
	if (Key == EKeys::A || Key == EKeys::Left || Key == EKeys::Gamepad_DPad_Left) { Board->Cycle(-1); return FReply::Handled(); }
	if (Key == EKeys::D || Key == EKeys::Right || Key == EKeys::Gamepad_DPad_Right) { Board->Cycle(1); return FReply::Handled(); }
	if (Key == EKeys::S || Key == EKeys::Down) { Board->Select(INDEX_NONE); return FReply::Handled(); }
	return FReply::Unhandled();
}

// ============================================================================================ the grate
static const FLinearColor Sewer = FLinearColor::FromSRGBColor(FColor(150, 226, 140));

UNSQuests* SNSGrate::Quests() const { return PC.IsValid() ? UNSQuests::Get(PC.Get()) : nullptr; }
int32 SNSGrate::Contact() const { return Grate.IsValid() ? Grate->ContactIndex() : INDEX_NONE; }

void SNSGrate::Construct(const FArguments& Args)
{
	PC = Args._PC;
	Grate = Args._Grate;
	OnClose = Args._OnClose;
	SAssignNew(Body, SBox).WidthOverride(980.f);
	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 30, 0, 0)
		[
			SNew(SBorder).BorderImage(Round(FLinearColor(0.03f, 0.04f, 0.04f, 0.8f), 14.f)).Padding(FMargin(22, 4, 22, 8))
			[
				SNew(STextBlock).Font(HandFont(30)).ColorAndOpacity(FSlateColor(Sewer))
				.Text_Lambda([this] {
					UNSQuests* Q = Quests();
					const int32 C = Contact();
					return Str(Q && Q->Contacts.IsValidIndex(C) && Q->Contacts[C].bMet ? TEXT("the Underground") : TEXT("...down in the drain"));
				})
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)
		[ Body.ToSharedRef() ]
	];
	UNSQuests* Q = Quests();
	const int32 C = Contact();
	for (int32 i = 0; Q && i < Q->Cards.Num(); ++i) if (Q->Cards[i].State != ENSCardState::Hidden) Known.Add(i);
	if (!Q || !Q->Contacts.IsValidIndex(C)) { Say({ { 0, TEXT("...") } }); return; }
	const FNSContact& K = Q->Contacts[C];
	if (!K.bMet && K.Intro.Num() > 0)
	{
		bIntro = true;
		Say(K.Intro);
	}
	else Say({ { 0, K.Hello.Num() > 0 ? K.Hello[FMath::RandRange(0, K.Hello.Num() - 1)] : FString(TEXT("Got something for us?")) } });
}

void SNSGrate::Say(const TArray<FNSContact::FLine>& Lines)
{
	Queue = Lines;
	At = -1;
	bMenu = false;
	Next();
}

void SNSGrate::Next()
{
	if (bMenu) return;
	++At;
	if (At >= Queue.Num())
	{
		UNSQuests* Q = Quests();
		if (bIntro && Q) { bIntro = false; Q->OnTalked(Contact()); }
		CatchNotes();
		ShowMenu();
		return;
	}
	const FNSContact::FLine& L = Queue[At];
	if (UAudioComponent* Old = VoiceComp.Get()) Old->Stop();
	if (ANSGrate* G = Grate.Get())
	{
		G->SetSpeaker(L.Who);
		// their voice, up out of the drain (Dec 31); just the psst if there's no clip yet
		UNSQuests* Q = Quests();
		UAudioComponent* A = nullptr;
		if (!Q || NSVoice::Speak(G, NSVoice::VoiceFor(Q->SpeakerName(Contact(), L.Who)), L.Say, G->GetRootComponent(), 0.9f, 1400.f, &A) < 0.f)
			NS::Play(G, TEXT("S_Psst"), G->GetActorLocation(), 0.5f, L.Who == 1 ? FMath::FRandRange(1.15f, 1.3f) : FMath::FRandRange(0.85f, 1.f), 1400.f);
		VoiceComp = A;
	}
	Rebuild();
}

void SNSGrate::CatchNotes()
{
	UNSQuests* Q = Quests();
	for (int32 i = 0; Q && i < Q->Cards.Num(); ++i)
	{
		if (Q->Cards[i].State == ENSCardState::Hidden || Known.Contains(i)) continue;
		Known.Add(i);
		if (Q->Cards[i].State == ENSCardState::Known) Note = FString::Printf(TEXT("Mental note:  \"%s\""), *Q->Cards[i].Text);
	}
}

void SNSGrate::ShowMenu()
{
	bMenu = true;
	Menu.Reset();
	if (UNSQuests* Q = Quests())
	{
		for (int32 i = 0; i < Q->Cards.Num(); ++i) if (Q->Cards[i].State == ENSCardState::Pinned) Menu.Add(i);
		Menu.StableSort([Q](int32 A, int32 B) { return Q->Cards[A].KnownAt < Q->Cards[B].KnownAt; });
	}
	Rebuild();
}

void SNSGrate::PassCard(int32 Card)
{
	UNSQuests* Q = Quests();
	if (!bMenu || !Q || !Q->Cards.IsValidIndex(Card) || Q->Cards[Card].State != ENSCardState::Pinned || Q->Cards[Card].bPassed) return;
	bool bUseful = false;
	const TArray<FNSContact::FLine> Lines = Q->PassAlong(Contact(), Card, bUseful);
	if (PC.IsValid()) NS::Play2D(PC.Get(), TEXT("S_Pickup"), 0.4f, bUseful ? 1.1f : 0.8f);
	Note.Reset();
	Say(Lines);
}

void SNSGrate::Rebuild()
{
	UNSQuests* Q = Quests();
	const int32 C = Contact();
	const FLinearColor Blue = FLinearColor::FromSRGBColor(FColor(30, 48, 140));
	auto Key = [](const FString& K, const FString& What) -> TSharedRef<SWidget> {
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(14, 0, 6, 0)
			[ SNew(SBorder).BorderImage(Round(FLinearColor(1, 1, 1, .92f), 6.f)).Padding(FMargin(7, 1))[ Text(Str(K), 11, true, Ink) ] ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Text(Str(What), 13, true, FLinearColor(1, 1, 1, .85f)) ];
	};
	TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
	if (!bMenu && Queue.IsValidIndex(At))
	{
		const FNSContact::FLine& L = Queue[At];
		V->AddSlot().AutoHeight()[ Text(Str(Q ? Q->SpeakerName(C, L.Who) : FString(TEXT("???"))), 15, true, Sewer) ];
		V->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
		[ SNew(STextBlock).Font(Font(21)).ColorAndOpacity(FSlateColor(FLinearColor::White)).WrapTextAt(930.f).Text(Str(L.Say)) ];
		V->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 10, 0, 0)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[ Key(TEXT("Click / Space"), TEXT("go on")) ]
			+ SHorizontalBox::Slot().AutoWidth()[ Key(TEXT("Esc"), TEXT("leave")) ]
		];
	}
	else if (bTunnels)
	{
		// the Underground's tunnels: every grate you've been to, in either building
		const UNSCarry* Cr = PC.IsValid() ? UNSCarry::Get(PC.Get()) : nullptr;
		const FString Here = Grate.IsValid() ? Grate->StopId : FString();
		V->AddSlot().AutoHeight()[ Text(Str(Q ? Q->SpeakerName(C, 0) : FString(TEXT("Mole"))), 15, true, Sewer) ];
		V->AddSlot().AutoHeight().Padding(0, 4, 0, 10)
		[ SNew(STextBlock).Font(Font(19)).ColorAndOpacity(FSlateColor(FLinearColor::White)).WrapTextAt(930.f)
		  .Text(Str(TEXT("Where to? Down here it's all one place. Stay close and mind the drop."))) ];
		TunnelStops.Reset();
		TSharedRef<SWrapBox> W = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(8.f, 8.f));
		for (int32 k = 0; Cr && k < Cr->Stops.Num(); ++k)
		{
			const FNSStop& St = Cr->Stops[k];
			const bool bHere = St.Id == Here;
			const int32 Num = TunnelStops.Add(St.Id) + 1;
			const FString Id = St.Id;
			W->AddSlot()
			[
				SNew(SButton).ButtonStyle(ButtonStyle(Paper)).ContentPadding(FMargin(10, 4, 14, 6)).IsEnabled(!bHere)
				.OnClicked_Lambda([this, Id] {
					if (ANSPlayerController* NPC = Cast<ANSPlayerController>(PC.Get())) NPC->TravelTo(Id);
					return FReply::Handled();
				})
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
					[ SNew(SBorder).BorderImage(Round(Ink, 6.f)).Padding(FMargin(7, 1))[ Text(Str(FString::FromInt(Num)), 11, true, FLinearColor::White) ] ]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[ SNew(STextBlock).Font(HandFont(22)).ColorAndOpacity(FSlateColor(Blue)).Text(Str(St.Name)) ]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
					[ Text(Str(bHere ? TEXT("you're here") : TEXT("")), 11, true, FLinearColor::FromSRGBColor(FColor(30, 120, 100))) ]
				]
			];
		}
		V->AddSlot().AutoHeight()[ W ];
		V->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 12, 0, 0)
		[
			SNew(SButton).ButtonStyle(ButtonStyle(FLinearColor(.85f, .82f, .78f))).ContentPadding(FMargin(14, 6))
			.OnClicked_Lambda([this] { bTunnels = false; Rebuild(); return FReply::Handled(); })
			[ Text(Str(TEXT("Never mind.   [Esc]")), 13, true, Ink) ]
		];
	}
	else
	{
		if (!Note.IsEmpty())
		{
			V->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 0, 0, 10)
			[
				SNew(SBorder).BorderImage(Round(FLinearColor::FromSRGBColor(FColor(255, 236, 140)), 4.f)).Padding(FMargin(14, 2, 16, 6))
				[ SNew(STextBlock).Font(HandFont(22)).ColorAndOpacity(FSlateColor(Blue)).Text(Str(Note)) ]
			];
		}
		if (Menu.Num() == 0)
		{
			const FNSContact* K = Q && Q->Contacts.IsValidIndex(C) ? &Q->Contacts[C] : nullptr;
			const FString Empty = K && K->Empty.Num() > 0 ? K->Empty[0] : FString(TEXT("Nothing written down? Pin it on your board first, then bring it here."));
			V->AddSlot().AutoHeight()[ Text(Str(Q ? Q->SpeakerName(C, 0) : FString(TEXT("???"))), 15, true, Sewer) ];
			V->AddSlot().AutoHeight().Padding(0, 4, 0, 0)
			[ SNew(STextBlock).Font(Font(19)).ColorAndOpacity(FSlateColor(FLinearColor::White)).WrapTextAt(930.f).Text(Str(Empty)) ];
		}
		else
		{
			V->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[ Text(Str(TEXT("Pass something down the grate:")), 15, true, Sun) ];
			TSharedRef<SWrapBox> W = SNew(SWrapBox).UseAllottedSize(true).InnerSlotPadding(FVector2D(8.f, 8.f));
			for (int32 k = 0; k < Menu.Num(); ++k)
			{
				const int32 Card = Menu[k];
				const FNSCard& Cd = Q->Cards[Card];
				W->AddSlot()
				[
					SNew(SButton).ButtonStyle(ButtonStyle(Paper)).ContentPadding(FMargin(10, 4, 14, 6)).IsEnabled(!Cd.bPassed)
					.OnClicked_Lambda([this, Card] { PassCard(Card); return FReply::Handled(); })
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(SBorder).BorderImage(Round(Ink, 6.f)).Padding(FMargin(7, 1))[ Text(Str(FString::FromInt(k + 1)), 11, true, FLinearColor::White) ] ]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[ SNew(STextBlock).Font(HandFont(22)).ColorAndOpacity(FSlateColor(Blue)).Text(Str(Cd.bPhoto ? FString::Printf(TEXT("Photo: %s"), *Cd.Text) : Cd.Text)) ]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8, 0, 0, 0)
						[ Text(Str(Cd.bPassed ? TEXT("passed down") : TEXT("")), 11, true, FLinearColor::FromSRGBColor(FColor(104, 52, 160))) ]
					]
				];
			}
			V->AddSlot().AutoHeight()[ W ];
		}
		// the tunnels, once there's somewhere else to go
		const UNSCarry* Cr = PC.IsValid() ? UNSCarry::Get(PC.Get()) : nullptr;
		const FString Here = Grate.IsValid() ? Grate->StopId : FString();
		const bool bElsewhere = Cr && Cr->Stops.ContainsByPredicate([&](const FNSStop& S) { return S.Id != Here; });
		V->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 12, 0, 0)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 10, 0)
			[
				SNew(SButton).ButtonStyle(ButtonStyle(Sewer)).ContentPadding(FMargin(14, 6))
				.Visibility(bElsewhere ? EVisibility::Visible : EVisibility::Collapsed)
				.OnClicked_Lambda([this] { bTunnels = true; Rebuild(); return FReply::Handled(); })
				[ Text(Str(TEXT("Take the tunnels...   [T]")), 13, true, Ink) ]
			]
			+ SHorizontalBox::Slot().AutoWidth()
			[
				SNew(SButton).ButtonStyle(ButtonStyle(FLinearColor(.85f, .82f, .78f))).ContentPadding(FMargin(14, 6))
				.OnClicked_Lambda([this] { OnClose.ExecuteIfBound(); return FReply::Handled(); })
				[ Text(Str(TEXT("That's all. Back to work.   [Esc]")), 13, true, Ink) ]
			]
		];
	}
	Body->SetContent(SNew(SBorder).BorderImage(Round(FLinearColor(0.03f, 0.04f, 0.04f, 0.88f), 16.f)).Padding(FMargin(22, 14, 22, 14))[ V ]);
}

FReply SNSGrate::OnMouseButtonDown(const FGeometry& G, const FPointerEvent& E)
{
	if (!bMenu) Next();
	return FReply::Handled();
}

FReply SNSGrate::OnKeyDown(const FGeometry& G, const FKeyEvent& K)
{
	const FKey Key = K.GetKey();
	if (bTunnels && (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)) { bTunnels = false; Rebuild(); return FReply::Handled(); }
	if (Key == EKeys::Escape || Key == EKeys::Tab || Key == EKeys::E || Key == EKeys::Gamepad_FaceButton_Right)
	{
		OnClose.ExecuteIfBound();
		return FReply::Handled();
	}
	if (bMenu && !bTunnels && Key == EKeys::T)
	{
		const UNSCarry* Cr = PC.IsValid() ? UNSCarry::Get(PC.Get()) : nullptr;
		const FString Here = Grate.IsValid() ? Grate->StopId : FString();
		if (Cr && Cr->Stops.ContainsByPredicate([&](const FNSStop& S) { return S.Id != Here; })) { bTunnels = true; Rebuild(); }
		return FReply::Handled();
	}
	if (bTunnels)
	{
		static const FKey TNums[] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
		for (int32 i = 0; i < 9; ++i)
		{
			if (Key == TNums[i] && TunnelStops.IsValidIndex(i))
			{
				if (ANSPlayerController* NPC = Cast<ANSPlayerController>(PC.Get())) NPC->TravelTo(TunnelStops[i]);
				return FReply::Handled();
			}
		}
		return FReply::Unhandled();
	}
	if (!bMenu && (Key == EKeys::SpaceBar || Key == EKeys::Enter || Key == EKeys::Gamepad_FaceButton_Bottom)) { Next(); return FReply::Handled(); }
	static const FKey Nums[] = { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine };
	for (int32 i = 0; i < 9; ++i)
	{
		if (Key == Nums[i] && bMenu && Menu.IsValidIndex(i)) { PassCard(Menu[i]); return FReply::Handled(); }
	}
	return FReply::Unhandled();
}
