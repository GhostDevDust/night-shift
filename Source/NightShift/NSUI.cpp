#include "NSUI.h"
#include "NSStory.h"
#include "NSCharacter.h"
#include "NSPlant.h"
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
}
using namespace NSUI;

// ============================================================================================ HUD
UNSStory* SNSHud::Story() const { return PC.IsValid() ? UNSStory::Get(PC.Get()) : nullptr; }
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
			.Visibility_Lambda([this, Vis] { UNSStory* S = Story(); return Vis(S && S->Equipped == ENSTool::Polaroid); })
			.BorderImage(Outline(FLinearColor(1, 1, 1, .55f), 24.f, 3.f))
		]

		// objective card
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(28, 24))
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
					SNew(STextBlock).Font(Font(17, true)).ColorAndOpacity(FSlateColor(FLinearColor::White))
					.Text_Lambda([this] { UNSStory* S = Story(); return S ? S->ObjectiveText() : FText::GetEmpty(); })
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
				.Visibility_Lambda([this, Vis] { ANSCharacter* J = Janitor(); return Vis(J && !J->FocusPrompt.IsEmpty()); })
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
					.Text_Lambda([this] { UNSStory* S = Story(); return Str(S && S->Photos.IsValidIndex(S->ShowPhoto) && S->Photos[S->ShowPhoto].bAlien ? TEXT("...WHAT is that?!") : TEXT("night shift, aisle 3")); })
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
					.Text_Lambda([this] { UNSStory* S = Story(); return FText::FromString(FString::Printf(TEXT("The Underground: %d followers"), S ? S->Followers : 0)); })
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[ Text(Str(TEXT("They're watching. So are we.   —   Night Shift demo")), 15, false, FLinearColor(1, 1, 1, .7f)) ]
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
	if (S->Stage == ENSStage::BackToCloset && S->Inbox[Mail].Subject == TEXT("you saw it too")) S->SetStage(ENSStage::CraftCamera);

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
