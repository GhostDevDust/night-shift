#include "NSStory.h"
#include "Engine/World.h"
#include "Engine/TextureRenderTarget2D.h"
#include "NSAssets.h"
#include "NSCarry.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Components/AudioComponent.h"
#include "NSPlant.h"
#include "EngineUtils.h"

UNSStory* UNSStory::Get(const UObject* WorldContext)
{
	const UWorld* W = WorldContext ? WorldContext->GetWorld() : nullptr;
	return W ? W->GetSubsystem<UNSStory>() : nullptr;
}

void UNSStory::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	{
		const FString Map = UNSCarry::MapOf(&World);
		const TCHAR* Track = Map.Contains(TEXT("Lvl_Bank")) || Map.Contains(TEXT("Lvl_Street")) ? TEXT("M_LightsOut") : Map.Contains(TEXT("Lvl_Plant")) ? TEXT("M_GraveyardShift") : nullptr;
		if (Track) if (USoundBase* Snd = NS::Sound(Track)) { Music = UGameplayStatics::SpawnSound2D(&World, Snd, 0.01f, 1.f, 0.f, nullptr, false, false); MusicVol = 0.f; }
	}
	Recipes.Add({ TEXT("Polaroid"), ENSTool::Polaroid, { TEXT("BustedPolaroid"), TEXT("DuctTape") },
		TEXT("Tape the cracked case shut. The lens still works... and it sees more than it should.") });
	Recipes.Add({ TEXT("MopDriver"), ENSTool::MopDriver, { TEXT("Screwdriver"), TEXT("DuctTape") },
		TEXT("Tape the screwdriver to the end of your mop. Reaches screws way up high. Still mops."), ENSTool::Mop, true });
	Recipes.Add({ TEXT("TapeLight"), ENSTool::TapeLight, { TEXT("Flashlight"), TEXT("DuctTape") },
		TEXT("Hold it to see, or stick it on any wall or floor. Light where you want it... and people come see who left it."), ENSTool::None, false });
	Recipes.Add({ TEXT("TinfoilHat"), ENSTool::None, { TEXT("Foil"), TEXT("DuctTape") },
		TEXT("Blocks the broadcast. Probably. Looks great either way.") });

	// back from another building: pick up where you left off
	if (const UNSCarry* C = UNSCarry::Get(this); C && C->HasSave())
	{
		C->RestoreStory(this);
		C->RestoreWorld(&World);
		return;
	}
	Mail(TEXT("Mr. Plimpton (Floor Supervisor)"), TEXT("URGENT: mess on Line 3"),
		TEXT("Custodians,\n\nOne of the product got loose on the kill floor and made a mess by the Grinder. "
			 "One of you clean it up. The other, walk the product back to its pen. "
			 "The executives are touring the floor tonight. Smile.\n\nThe product is happy. You are happy. We are all happy here.\n\n"
			 "- Mr. Plimpton\nHappy Acres Meat Co."));
}

void UNSStory::Tick(float Dt)
{
	for (int32 i = bPauseToasts ? -1 : Toasts.Num() - 1; i >= 0; --i)
	{
		Toasts[i].Time -= Dt;
		if (Toasts[i].Time <= 0.f) Toasts.RemoveAt(i);
	}
	FlashT = FMath::Max(0.f, FlashT - Dt);
	if (Music) // the music: a fade in, then louder the more suspicious the nearest guard is
	{
		float Tension = 0.f;
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (It->bGuard) Tension = FMath::Max(Tension, It->Suspicion);
		Tension = FMath::Max(Tension, ChaseHeat);
		const float Want = 0.32f + 0.4f * Tension;
		MusicVol = FMath::FInterpTo(MusicVol, Want, Dt, 1.5f);
		Music->SetVolumeMultiplier(FMath::Max(0.01f, MusicVol));
	}
	if (ShowPhotoT > 0.f) { ShowPhotoT -= Dt; if (ShowPhotoT <= 0.f) ShowPhoto = -1; }

	// the underground grows while there are posts out there
	for (FNSPost& P : Posts)
	{
		P.Age += Dt;
		const float Rate = Photos.IsValidIndex(P.Photo) && Photos[P.Photo].bAlien ? 2.2f : 0.3f;
		if (FMath::FRand() < Rate * Dt * 2.f) { P.Likes++; }
		FollowerAccum += Rate * Dt * FMath::Max(0.2f, 1.5f - P.Age / 60.f);
	}
	while (FollowerAccum >= 1.f) { FollowerAccum -= 1.f; Followers++; }
	if (Stage == ENSStage::Done && !bEndSeen)
	{
		DoneT += Dt;
		// night one's over: on to night two, the bank (if it's been built)
		if (DoneT > 13.f && !bTravelled && FPackageName::DoesPackageExist(TEXT("/Game/NightShift/Maps/Lvl_Bank")))
		{
			bTravelled = true;
			if (UNSCarry* C = UNSCarry::Get(this)) C->Go(GetWorld(), TEXT("/Game/NightShift/Maps/Lvl_Bank"));
			else UGameplayStatics::OpenLevel(this, TEXT("/Game/NightShift/Maps/Lvl_Bank"));
		}
	}
	if (EndT >= 0.f) EndT += Dt;
}

void UNSStory::SetStage(ENSStage S)
{
	if (S == Stage) return;
	Stage = S;
	switch (S)
	{
	case ENSStage::RockPaper: Toast(TEXT("Talk to Gus: who mops?"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::GrabMop: Toast(TEXT("New objective: grab your mop"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::CleanMess: Toast(TEXT("Find the mess by the Grinder"), FLinearColor(1.f, .85f, .3f)); break;
	// BackToCloset: the Underground's call says it (UNSQuests), no toast
	case ENSStage::FindCamera: Toast(TEXT("Find what they left behind the toilet (restroom, end stall)"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::CraftCamera: Toast(TEXT("Tape it back together (laptop: Craft)"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::EquipCamera: Toast(TEXT("Equip the Polaroid on your laptop (Gear)"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::PhotoBoss: Toast(TEXT("Get a picture of Mr. Plimpton"), FLinearColor(1.f, .85f, .3f)); break;
	case ENSStage::PostIt: Toast(TEXT("...what IS that? Get it online. Back to the laptop."), FLinearColor(.7f, 1.f, .6f), 6.f); break;
	case ENSStage::Done: DoneT = 0.f; break;
	default: break;
	}
}

FText UNSStory::ObjectiveText() const
{
	if (!ChaseObjective.IsEmpty()) return FText::FromString(ChaseObjective);
	if (!MissionObjective.IsEmpty()) return FText::FromString(MissionObjective);
	switch (Stage)
	{
	case ENSStage::CheckLaptop: return FText::FromString(TEXT("Check your laptop"));
	case ENSStage::RockPaper: return FText::FromString(TEXT("Settle who mops: talk to Gus"));
	case ENSStage::GrabMop: return FText::FromString(TEXT("You lost. Grab your mop"));
	case ENSStage::CleanMess:
		if (MessCleaned >= MessTotal && !bGusGone) return FText::FromString(TEXT("All clean. Go see what's keeping Gus"));
		return FText::FromString(FString::Printf(TEXT("Clean up the mess by the Grinder  (%d/%d)"), MessCleaned, MessTotal));
	case ENSStage::BackToCloset: return FText::FromString(TEXT("Head back to your closet"));
	case ENSStage::FindCamera: return FText::FromString(TEXT("Look behind the toilet in the restroom's end stall"));
	case ENSStage::CraftCamera: return FText::FromString(TEXT("Fix the Polaroid (laptop: Craft)"));
	case ENSStage::EquipCamera: return FText::FromString(TEXT("Equip the Polaroid (laptop: Gear)"));
	case ENSStage::PhotoBoss: return FText::FromString(TEXT("Photograph Mr. Plimpton"));
	case ENSStage::PostIt: return FText::FromString(TEXT("Post the photo (laptop: Post)"));
	default: return FText::FromString(TEXT("The Underground is growing..."));
	}
}

void UNSStory::OnMessCleaned()
{
	MessCleaned++;
	// done before the claw's got Gus: stay on the floor (the Underground call moves things on once he's gone)
	if (MessCleaned >= MessTotal && Stage == ENSStage::CleanMess && bGusGone)
	{
		SetStage(ENSStage::BackToCloset);
	}
}

void UNSStory::Toast(const FString& Text, FLinearColor Color, float Seconds)
{
	Toasts.Add({ Text, Seconds, Color });
	if (Toasts.Num() > 4) Toasts.RemoveAt(0);
}

void UNSStory::AddItem(FName Id, int32 N)
{
	Items.FindOrAdd(Id) += N;
	NS::Play2D(this, TEXT("S_Pickup"), 0.7f);
	Toast(FString::Printf(TEXT("+ %s"), *ItemName(Id).ToString()), FLinearColor(.8f, 1.f, .8f), 3.f);
	if (Id == TEXT("Memo"))
	{
		Mail(TEXT("(found in a vent)"), TEXT("PERSONNEL - LINE 3 - DO NOT CIRCULATE"),
			TEXT("Monthly intake:\n  Product: 11,940 head\n  Personnel transfers to Line 3: 6\n\n"
				 "Transfers are to be processed with the product. Paperwork is to be processed with the transfers.\n\n"
				 "Reminder: staff who ask about transfers are themselves eligible for transfer.\n\n- Mgmt"));
		Toast(TEXT("There's writing on it... (laptop: Inbox)"), FLinearColor(.6f, .9f, 1.f));
	}
	if (Id == TEXT("BustedPolaroid"))
	{
		// what the Underground left behind the toilet, with a note taped to it
		Mail(TEXT("(a note taped to the camera)"), TEXT("POINT IT AT YOUR BOSS"),
			TEXT("Tape it up. There's tape in your closet.\n\nThen point it at your boss. The lens doesn't lie. Their faces do.\n\n- M & P\n(down below)"));
		Toast(TEXT("There's a note taped to it (laptop: Inbox)"), FLinearColor(.6f, .9f, 1.f));
		if (Stage < ENSStage::CraftCamera) SetStage(ENSStage::CraftCamera);
	}
	if (Id == TEXT("Mop"))
	{
		OwnedTools.Add(ENSTool::Mop);
		Equip(ENSTool::Mop);
		if (Stage <= ENSStage::GrabMop) SetStage(ENSStage::CleanMess);
	}
}

FText UNSStory::ItemName(FName Id)
{
	static const TMap<FName, FString> Names = {
		{ TEXT("DuctTape"), TEXT("Duct Tape") }, { TEXT("BustedPolaroid"), TEXT("Busted Polaroid") },
		{ TEXT("Foil"), TEXT("Tinfoil") }, { TEXT("Mop"), TEXT("Mop") }, { TEXT("Polaroid"), TEXT("Polaroid Camera") },
		{ TEXT("TinfoilHat"), TEXT("Tinfoil Hat") }, { TEXT("Keycard"), TEXT("Keycard") },
		{ TEXT("Screwdriver"), TEXT("Screwdriver") }, { TEXT("Flashlight"), TEXT("Flashlight") }, { TEXT("Memo"), TEXT("Crumpled Memo") },
		{ TEXT("MopDriver"), TEXT("Mop-Driver") }, { TEXT("TapeLight"), TEXT("Tape Light") },
	};
	const FString* S = Names.Find(Id);
	return FText::FromString(S ? *S : Id.ToString());
}

FText UNSStory::ToolName(ENSTool T)
{
	switch (T)
	{
	case ENSTool::Mop: return FText::FromString(TEXT("Mop"));
	case ENSTool::MopDriver: return FText::FromString(TEXT("Mop-Driver"));
	case ENSTool::Polaroid: return FText::FromString(TEXT("Polaroid"));
	case ENSTool::TapeLight: return FText::FromString(TEXT("Tape Light"));
	default: return FText::FromString(TEXT("Empty hands"));
	}
}

bool UNSStory::Equip(ENSTool T)
{
	if (T != ENSTool::None && !OwnedTools.Contains(T)) return false;
	Equipped = T;
	if (T == ENSTool::Polaroid && Stage <= ENSStage::EquipCamera && Stage >= ENSStage::CraftCamera) SetStage(ENSStage::PhotoBoss);
	return true;
}

bool UNSStory::CanCraft(int32 I) const
{
	if (!Recipes.IsValidIndex(I)) return false;
	if (Recipes[I].NeedTool != ENSTool::None && !OwnedTools.Contains(Recipes[I].NeedTool)) return false;
	if (Recipes[I].Tool != ENSTool::None && OwnedTools.Contains(Recipes[I].Tool)) return false;   // already have it
	for (const FName& In : Recipes[I].In)
	{
		const int32* N = Items.Find(In);
		if (!N || *N <= 0) return false;
	}
	return true;
}

bool UNSStory::Craft(int32 I)
{
	if (!CanCraft(I)) return false;
	for (const FName& In : Recipes[I].In) Items[In]--;
	const FRecipe& R = Recipes[I];
	Items.FindOrAdd(R.Out)++;
	if (R.Tool != ENSTool::None)
	{
		OwnedTools.Add(R.Tool);
		if (R.bReplaces && R.NeedTool != ENSTool::None)
		{
			OwnedTools.Remove(R.NeedTool);
			if (Equipped == R.NeedTool) Equipped = R.Tool;
		}
	}
	Toast(FString::Printf(TEXT("Crafted: %s"), *ItemName(R.Out).ToString()), FLinearColor(.8f, 1.f, .8f), 3.f);
	NS::Play2D(this, TEXT("S_Pickup"), 0.7f, 1.3f);
	if (R.Tool == ENSTool::Polaroid && Stage <= ENSStage::CraftCamera) SetStage(ENSStage::EquipCamera);
	return true;
}

void UNSStory::Mail(const FString& From, const FString& Subject, const FString& Body)
{
	FNSEmail E; E.From = From; E.Subject = Subject; E.Body = Body;
	Inbox.Insert(E, 0);
}

int32 UNSStory::Unread() const
{
	int32 N = 0;
	for (const FNSEmail& E : Inbox) N += E.bRead ? 0 : 1;
	return N;
}

void UNSStory::Post(int32 Photo, const FString& Caption)
{
	if (!Photos.IsValidIndex(Photo)) return;
	FNSPost P; P.Photo = Photo; P.Caption = Caption;
	Posts.Insert(P, 0);
	Photos[Photo].bPosted = true;
	if (Photos[Photo].bAlien)
	{
		FollowerAccum += 3.f;
		UNSCarry::AddHeat(this, 1, this); // (the truth gets out, and they notice who's putting it there)
		if (Stage == ENSStage::PostIt) SetStage(ENSStage::Done);
	}
	Toast(TEXT("Posted to The Underground"), FLinearColor(.6f, 1.f, .6f));
	NS::Play2D(this, TEXT("S_Sparkle"), 0.6f, 1.2f);
}

TArray<FString> UNSStory::Captions(bool bAlien)
{
	if (bAlien)
	{
		return { TEXT("THIS is who signs our paychecks."), TEXT("Look closer at Happy Acres."),
				 TEXT("The product is NOT happy. Neither am I.") };
	}
	return { TEXT("Another beautiful night at the plant."), TEXT("Something smells wrong here (besides the cows)."),
			 TEXT("Does anyone else work night shift?") };
}
