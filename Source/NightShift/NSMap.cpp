#include "NSMap.h"
#include "NSChase.h"
#include "NSStealth.h"
#include "NSStory.h"
#include "NSPlant.h"
#include "NSInteract.h"
#include "NSGrate.h"
#include "NSCharacter.h"
#include "NSFloors.h"
#include "NightShift.h"
#include "EngineUtils.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Rendering/DrawElements.h"

namespace
{
	/** One level's page: the drawing (small and big) and the world rectangle it covers. */
	struct FPage
	{
		bool bOk = false;
		FVector2D W0 = FVector2D::ZeroVector, W1 = FVector2D(1, 1);      // world X/Y at the image's top-left and bottom-right
		FVector2D Px = FVector2D(1, 1);                                 // image size (the small one)
		FSlateBrush Small, Big;
	};

	UTexture2D* LoadPng(const FString& Path)
	{
		if (!FPaths::FileExists(Path)) return nullptr;
		UTexture2D* T = FImageUtils::ImportFileAsTexture2D(Path);
		if (T) { T->AddToRoot(); T->Filter = TF_Trilinear; T->UpdateResource(); }
		return T;
	}

	void SetBrush(FSlateBrush& B, UTexture2D* T)
	{
		B.SetResourceObject(T);
		B.ImageSize = T ? FVector2D(T->GetSizeX(), T->GetSizeY()) : FVector2D(1, 1);
		B.DrawAs = ESlateBrushDrawType::Image;
	}

	/** The page for the floor you're on: the plant's other floors (Dec 30) have their own pages, <Level>_B and
	 *  <Level>_2, when Tools/make_maps.py has drawn them. */
	FString PageName(const UObject* Ctx)
	{
		FString Level = Ctx ? UGameplayStatics::GetCurrentLevelName(Ctx, true) : FString();
		const APlayerController* PC = Cast<APlayerController>(Ctx);
		const APawn* J = UGameplayStatics::GetPlayerPawn(Ctx, 0);
		if (PC && PC->GetPawn()) J = PC->GetPawn();
		const int32 F = J ? NSFloors::Of(J->GetActorLocation().Z - 90.f) : 1;
		if (F != 1)
		{
			const FString Floor = Level + (F == 0 ? TEXT("_B") : TEXT("_2"));
			static TMap<FString, bool> Has;
			bool* Known = Has.Find(Floor);
			if (!Known) Known = &Has.Add(Floor, FPaths::FileExists(FPaths::ProjectDir() / TEXT("Data/maps") / Floor + TEXT(".json")));
			if (*Known) return Floor;
		}
		return Level;
	}

	const FPage& PageFor(const UObject* Ctx)
	{
		static TMap<FString, FPage> Pages;
		const FString Level = PageName(Ctx);
		if (FPage* P = Pages.Find(Level)) return *P;
		FPage& P = Pages.Add(Level);
		const FString Dir = FPaths::ProjectDir();
		FString Json;
		if (!FFileHelper::LoadFileToString(Json, *(Dir / TEXT("Data/maps") / Level + TEXT(".json")))) return P;
		TSharedPtr<FJsonObject> O;
		if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), O) || !O.IsValid()) return P;
		P.W0 = FVector2D(O->GetNumberField(TEXT("x0")), O->GetNumberField(TEXT("y0")));
		P.W1 = FVector2D(O->GetNumberField(TEXT("x1")), O->GetNumberField(TEXT("y1")));
		UTexture2D* S = LoadPng(Dir / TEXT("Art/maps") / Level + TEXT(".png"));
		UTexture2D* B = LoadPng(Dir / TEXT("Art/maps") / Level + TEXT("_big.png"));
		if (!S) { UE_LOG(LogNightShift, Warning, TEXT("map: no Art/maps/%s.png (Tools/maps.ps1)"), *Level); return P; }
		SetBrush(P.Small, S);
		SetBrush(P.Big, B ? B : S);
		P.Px = P.Small.ImageSize;
		P.bOk = true;
		return P;
	}

	const FSlateBrush* Sprite(const TCHAR* Name)
	{
		static TMap<FString, FSlateBrush> Cache;
		if (FSlateBrush* B = Cache.Find(Name)) return B;
		FSlateBrush& B = Cache.Add(Name);
		if (UTexture2D* T = LoadPng(FPaths::ProjectDir() / TEXT("Art/maps") / FString(Name) + TEXT(".png"))) SetBrush(B, T);
		return &B;
	}

	template <class T>
	bool Nearest(UWorld* W, const FVector& From, FVector& Out, TFunctionRef<bool(T*)> Pred)
	{
		float Best = FLT_MAX;
		for (TActorIterator<T> It(W); It; ++It)
		{
			if (!Pred(*It)) continue;
			const float D = FVector::Dist2D(From, It->GetActorLocation());
			if (D < Best) { Best = D; Out = It->GetActorLocation(); }
		}
		return Best < FLT_MAX;
	}
}

bool NSMap::HasPage(const UObject* Ctx) { return PageFor(Ctx).bOk; }

bool NSMap::Target(const UObject* Ctx, const FVector& From, FVector& Out)
{
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	if (!W) return false;
	if (const ANSChase* C = ANSChase::Running(Ctx)) return C->MapTarget(From, Out);
	if (const ANSMission* M = ANSMission::Get(Ctx); M && M->OwnsMap()) return M->MapTarget(From, Out);
	// night one: the story's objective (on another floor: the X goes on the freight lift)
	if (!StoryTarget(Ctx, From, Out)) return false;
	const int32 Here = NSFloors::Of(From.Z - 90.f);
	if (NSFloors::Of(Out.Z) != Here)
	{
		const ANSLift* L = ANSLift::Get(Ctx);
		if (!L) return false;
		Out = L->LandingPoint(Here);
	}
	return true;
}

bool NSMap::StoryTarget(const UObject* Ctx, const FVector& From, FVector& Out)
{
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	const UNSStory* S = UNSStory::Get(Ctx);
	if (!W || !S) return false;
	auto Laptop = [&] { return Nearest<ANSLaptop>(W, From, Out, [](ANSLaptop*) { return true; }); };
	switch (S->Stage)
	{
	case ENSStage::CheckLaptop: case ENSStage::CraftCamera: case ENSStage::EquipCamera: case ENSStage::PostIt: return Laptop();
	case ENSStage::RockPaper: return Nearest<ANSSupervisor>(W, From, Out, [](ANSSupervisor* P) { return P->bGus; });
	case ENSStage::GrabMop: return Nearest<ANSPickup>(W, From, Out, [](ANSPickup* P) { return P->Item == TEXT("Mop"); });
	case ENSStage::CleanMess:
		if (Nearest<ANSPoop>(W, From, Out, [](ANSPoop* P) { return !P->IsClean() && P->Job.IsEmpty(); })) return true;
		return !S->bGusGone && Nearest<ANSSupervisor>(W, From, Out, [](ANSSupervisor* P) { return P->bGus; });
	case ENSStage::Promoted: return Nearest<ANSSupervisor>(W, From, Out, [](ANSSupervisor* P) { return P->Body == TEXT("Hatch"); });
	case ENSStage::ArenaJob:
	{
		if (Nearest<ANSPoop>(W, From, Out, [](ANSPoop* P) { return !P->IsClean() && P->Job == TEXT("arena"); })) return true;
		// all clean: back up to the gallery (the trial's coming)
		for (TActorIterator<ANSArena> It(W); It; ++It) { Out = It->Gallery; return true; }
		return false;
	}
	case ENSStage::BackToCloset: return Nearest<ANSGrate>(W, From, Out, [](ANSGrate*) { return true; });
	case ENSStage::FindCamera:
		return Nearest<ANSPickup>(W, From, Out, [](ANSPickup* P) { return P->Item == TEXT("BustedPolaroid"); });
	case ENSStage::PhotoBoss: return Nearest<ANSSupervisor>(W, From, Out, [](ANSSupervisor* P) { return P->bBoss; });
	default: return false;
	}
}

// ============================================================================================ the widget
void SNSMap::Construct(const FArguments& Args)
{
	PC = Args._PC;
	bBig = Args._Big;
}

FVector2D SNSMap::ComputeDesiredSize(float) const
{
	const FPage& P = PageFor(PC.Get());
	const float Wd = bBig ? 1100.f : 390.f;
	const float Aspect = P.bOk ? P.Px.Y / FMath::Max(1.f, (float)P.Px.X) : 0.65f;
	// (a tall page is held by its height instead)
	if (bBig && Aspect > 0.62f) return FVector2D(680.f / Aspect, 680.f);
	return FVector2D(Wd, Wd * Aspect);
}

int32 SNSMap::OnPaint(const FPaintArgs& Args, const FGeometry& G, const FSlateRect& Cull, FSlateWindowElementList& Out,
	int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const
{
	const FPage& P = PageFor(PC.Get());
	if (!P.bOk || !PC.IsValid()) return Layer;
	const FVector2D Size = G.GetLocalSize();
	FSlateDrawElement::MakeBox(Out, Layer, G.ToPaintGeometry(Size, FSlateLayoutTransform()), bBig ? &P.Big : &P.Small,
		ESlateDrawEffect::None, FLinearColor::White);
	const APawn* J = PC->GetPawn();
	if (!J) return Layer + 1;
	auto ToPage = [&](const FVector& W) {
		const FVector2D U((W.X - P.W0.X) / (P.W1.X - P.W0.X), (W.Y - P.W0.Y) / (P.W1.Y - P.W0.Y));
		return FVector2D(FMath::Clamp(U.X, 0.03, 0.97) * Size.X, FMath::Clamp(U.Y, 0.04, 0.96) * Size.Y);
	};
	const float T = (float)FPlatformTime::Seconds();
	const float K = bBig ? 1.9f : 1.f;          // sprite scale
	// the red X: where you want to be
	FVector Goal;
	if (NSMap::Target(PC.Get(), J->GetActorLocation(), Goal))
	{
		const FSlateBrush* X = Sprite(TEXT("x"));
		const float S = 32.f * K * (1.f + 0.08f * FMath::Sin(T * 5.f));
		const FVector2D At = ToPage(Goal);
		FSlateDrawElement::MakeBox(Out, Layer + 1, G.ToPaintGeometry(FVector2D(S, S), FSlateLayoutTransform(At - FVector2D(S, S) * 0.5f)), X,
			ESlateDrawEffect::None, FLinearColor::White);
	}
	// the yellow circle: you (and a pencil tick for the way you're facing)
	{
		const FVector2D At = ToPage(J->GetActorLocation());
		const float Yaw = PC->GetControlRotation().Yaw;
		const FSlateBrush* Tick = Sprite(TEXT("tick"));
		const float TS = 40.f * K;
		// the tick points along +X of its image; the page has world X to the right and Y down, like yaw
		FSlateDrawElement::MakeRotatedBox(Out, Layer + 2, G.ToPaintGeometry(FVector2D(TS, TS), FSlateLayoutTransform(At - FVector2D(TS, TS) * 0.5f)), Tick,
			ESlateDrawEffect::None, FMath::DegreesToRadians(Yaw), TOptional<FVector2D>(), FSlateDrawElement::RelativeToElement, FLinearColor::White);
		const FSlateBrush* You = Sprite(TEXT("you"));
		const float S = 26.f * K;
		FSlateDrawElement::MakeBox(Out, Layer + 3, G.ToPaintGeometry(FVector2D(S, S), FSlateLayoutTransform(At - FVector2D(S, S) * 0.5f)), You,
			ESlateDrawEffect::None, FLinearColor::White);
	}
	return Layer + 4;
}
