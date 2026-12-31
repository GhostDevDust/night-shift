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
#include "NightShift.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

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

	LoadOrders();
	// back from another building: pick up where you left off
	if (const UNSCarry* C = UNSCarry::Get(this); C && C->HasSave())
	{
		C->RestoreStory(this);
		C->RestoreWorld(&World);
		CountOrders();
		return;
	}
	CountOrders();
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
	if (NextOrderT >= 0.f)
	{
		NextOrderT -= Dt;
		if (NextOrderT < 0.f) { const FString Id = NextOrder; NextOrder.Empty(); GiveOrder(Id); }
	}
	if (IsReading())
	{
		// walked off (or it's gone): put it down
		const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
		if (!ReadFrom.IsValid() || !J || FVector::Dist(J->GetActorLocation(), ReadFrom->GetActorLocation()) > 330.f) StopReading();
	}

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
	// Promoted: Ms. Hatch says it herself (ANSPromotion); ArenaJob: the work order's mail does
	// BackToCloset: the Underground's call says it (UNSQuests), no toast
	case ENSStage::FindCamera: Toast(TEXT("Signal & Imaging, Level 2: find the camera they threw out"), FLinearColor(1.f, .85f, .3f)); break;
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
	if (!SceneObjective.IsEmpty()) return FText::FromString(SceneObjective);
	FString Main = StageObjective();
	const FString More = OrderLines();
	if (!More.IsEmpty()) Main += (Main.IsEmpty() ? TEXT("") : TEXT("\n")) + More;
	return FText::FromString(Main);
}

FString UNSStory::StageObjective() const
{
	auto Str = [](const TCHAR* T) { return FString(T); };
	switch (Stage)
	{
	case ENSStage::Promoted: return Str(TEXT("Back to work... somebody's coming over"));
	case ENSStage::ArenaJob:
	{
		const int32 I = FindOrder(TEXT("arena"));
		if (!Orders.IsValidIndex(I)) return Str(TEXT("Work order: clean up Arena 1 (Sub-level B)"));
		const FNSOrder& O = Orders[I];
		if (O.bDone) return Str(TEXT("Arena 1 is clean. Get out before the next trial"));
		return FString::Printf(TEXT("%s  (%d/%d)"), *O.Objective, FMath::Min(O.Cleaned, O.Total), O.Total);
	}
	default: break;
	}
	return ObjectiveTextOld().ToString();
}

FText UNSStory::ObjectiveTextOld() const
{
	switch (Stage)
	{
	case ENSStage::CheckLaptop: return FText::FromString(TEXT("Check your laptop"));
	case ENSStage::RockPaper: return FText::FromString(TEXT("Settle who mops: talk to Gus"));
	case ENSStage::GrabMop: return FText::FromString(TEXT("You lost. Grab your mop"));
	case ENSStage::CleanMess:
		if (MessCleaned >= MessTotal && !bGusGone) return FText::FromString(TEXT("All clean. Go see what's keeping Gus"));
		return FText::FromString(FString::Printf(TEXT("Clean up the mess by the Grinder  (%d/%d)"), MessCleaned, MessTotal));
	case ENSStage::BackToCloset: return FText::FromString(TEXT("Head back to your closet"));
	case ENSStage::FindCamera: return FText::FromString(TEXT("Sneak into Signal & Imaging (Level 2) and find the camera they threw out"));
	case ENSStage::CraftCamera: return FText::FromString(TEXT("Fix the Polaroid (laptop: Craft)"));
	case ENSStage::EquipCamera: return FText::FromString(TEXT("Equip the Polaroid (laptop: Gear)"));
	case ENSStage::PhotoBoss: return FText::FromString(TEXT("Photograph Mr. Plimpton"));
	case ENSStage::PostIt: return FText::FromString(TEXT("Post the photo (laptop: Post)"));
	default: return FText::FromString(TEXT("The Underground is growing..."));
	}
}

void UNSStory::OnMessCleaned(const FString& Job)
{
	if (!Job.IsEmpty())
	{
		// a work order's mess (or one nobody's asked for yet)
		const int32 I = FindOrder(Job);
		if (!Orders.IsValidIndex(I)) return;
		FNSOrder& O = Orders[I];
		O.Cleaned++;
		if (O.bGiven && !O.bDone && O.Cleaned >= O.Total) CompleteOrder(I);
		return;
	}
	MessCleaned++;
	// done before the claw's got Gus: stay on the floor (the promotion comes once he's gone)
	if (MessCleaned >= MessTotal && Stage == ENSStage::CleanMess && bGusGone)
	{
		SetStage(ENSStage::Promoted);
	}
}

// --------------------------------------------------------------------------------------------- work orders
void UNSStory::LoadOrders()
{
	Orders.Reset();
	FString Json;
	const FString Path = FPaths::ProjectDir() / TEXT("Data/jobs/orders.json");
	if (!FFileHelper::LoadFileToString(Json, *Path)) return;
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		UE_LOG(LogNightShift, Warning, TEXT("orders: can't read %s"), *Path);
		return;
	}
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (!Root->TryGetArrayField(TEXT("orders"), List)) return;
	auto Str = [](const TSharedPtr<FJsonObject>& O, const TCHAR* K) { FString V; if (O.IsValid()) O->TryGetStringField(K, V); return V; };
	for (const TSharedPtr<FJsonValue>& V : *List)
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		if (!O.IsValid()) continue;
		FNSOrder R;
		R.Id = Str(O, TEXT("id"));
		R.Title = Str(O, TEXT("title"));
		R.Objective = Str(O, TEXT("objective"));
		R.Floor = Str(O, TEXT("floor"));
		R.Next = Str(O, TEXT("next"));
		double D = 10.0;
		if (O->TryGetNumberField(TEXT("next_delay"), D)) R.NextDelay = (float)D;
		R.DoneToast = Str(O, TEXT("done_toast"));
		const TSharedPtr<FJsonObject>* M = nullptr;
		if (O->TryGetObjectField(TEXT("mail"), M)) { R.From = Str(*M, TEXT("from")); R.Subject = Str(*M, TEXT("subject")); R.Body = Str(*M, TEXT("body")); }
		if (O->TryGetObjectField(TEXT("done_mail"), M)) { R.DoneFrom = Str(*M, TEXT("from")); R.DoneSubject = Str(*M, TEXT("subject")); R.DoneBody = Str(*M, TEXT("body")); }
		if (!R.Id.IsEmpty()) Orders.Add(R);
	}
}

int32 UNSStory::FindOrder(const FString& Id) const
{
	return Orders.IndexOfByPredicate([&](const FNSOrder& O) { return O.Id == Id; });
}

void UNSStory::CountOrders()
{
	for (FNSOrder& O : Orders)
	{
		int32 Dirty = 0;
		for (TActorIterator<ANSPoop> It(GetWorld()); It; ++It) if (It->Job == O.Id && !It->IsClean()) ++Dirty;
		// (an order for somewhere else: keep the count it had)
		if (Dirty > 0 || O.Total == 0) O.Total = Dirty + O.Cleaned;
	}
}

void UNSStory::GiveOrder(const FString& Id)
{
	const int32 I = FindOrder(Id);
	if (!Orders.IsValidIndex(I) || Orders[I].bGiven) return;
	FNSOrder& O = Orders[I];
	O.bGiven = true;
	if (!O.Subject.IsEmpty()) Mail(O.From, O.Subject, O.Body);
	Toast(FString::Printf(TEXT("New work order: %s  (laptop: Inbox)"), *O.Title), FLinearColor(1.f, .85f, .3f), 5.f);
	NS::Play2D(this, TEXT("S_Laptop"), 0.5f);
	if (O.Total > 0 && O.Cleaned >= O.Total) CompleteOrder(I);
}

void UNSStory::CompleteOrder(int32 I)
{
	if (!Orders.IsValidIndex(I) || Orders[I].bDone) return;
	FNSOrder& O = Orders[I];
	O.bDone = true;
	Toast(O.DoneToast.IsEmpty() ? FString::Printf(TEXT("Work order done: %s"), *O.Title) : O.DoneToast, FLinearColor(.7f, 1.f, .6f), 5.f);
	NS::Play2D(this, TEXT("S_Sparkle"), 0.7f, 0.9f);
	if (!O.DoneSubject.IsEmpty()) Mail(O.DoneFrom, O.DoneSubject, O.DoneBody);
	UNSCarry::AddHeat(this, -1, this);      // (a job done: they lose a little interest)
	if (!O.Next.IsEmpty()) { NextOrder = O.Next; NextOrderT = O.NextDelay; }
}

FString UNSStory::OrderLines() const
{
	FString Out;
	for (const FNSOrder& O : Orders)
	{
		if (!O.bGiven || O.bDone) continue;
		if (O.Id == TEXT("arena") && Stage == ENSStage::ArenaJob) continue;       // (the stage's own objective)
		if (!Out.IsEmpty()) Out += TEXT("\n");
		Out += FString::Printf(TEXT("Work order: %s  (%d/%d)"), *O.Title, FMath::Min(O.Cleaned, O.Total), O.Total);
	}
	return Out;
}

// --------------------------------------------------------------------------------------------- reading
void UNSStory::Read(AActor* From, const FString& Title, const FString& Body)
{
	ReadFrom = From;
	ReadTitle = Title;
	ReadBody = Body.IsEmpty() ? FString(TEXT("...")) : Body;
}

void UNSStory::StopReading()
{
	ReadFrom.Reset();
	ReadTitle.Empty();
	ReadBody.Empty();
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
		// the badge camera R&D threw out (Signal & Imaging, Level 2): the tag's still on it
		Mail(TEXT("(a tag tied to the camera)"), TEXT("R&D: DEFECTIVE - DESTROY"),
			TEXT("BADGE CAMERA #2\n\nFault: photographs staff AS-IS.\nDo not use for staff ID. Do not point at management.\n\nDESTROY.\n- R&D\n\n"
				 "(The case is cracked. The lens is fine. There's tape in your closet.)"));
		Toast(TEXT("Cracked, but the lens works. Tape it up (laptop: Craft)"), FLinearColor(.6f, .9f, 1.f));
		if (Stage < ENSStage::CraftCamera) SetStage(ENSStage::CraftCamera);
	}
	if (Id == TEXT("KeyRing"))
	{
		Toast(TEXT("There's a little flashlight on the ring.  F: on / off"), FLinearColor(1.f, .9f, .6f), 6.f);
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
		{ TEXT("MopDriver"), TEXT("Mop-Driver") }, { TEXT("TapeLight"), TEXT("Tape Light") }, { TEXT("KeyRing"), TEXT("Gus's Key Ring") },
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
