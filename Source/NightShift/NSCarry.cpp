#include "NSCarry.h"
#include "NSStory.h"
#include "NSInteract.h"
#include "NSPlant.h"
#include "NSQuests.h"
#include "NSStealth.h"
#include "Engine/GameInstance.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/Package.h"

UNSCarry* UNSCarry::Get(const UObject* Ctx)
{
	const UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<UNSCarry>() : nullptr;
}

FString UNSCarry::MapOf(const UWorld* W)
{
	return W ? UWorld::RemovePIEPrefix(W->GetOutermost()->GetName()) : FString();
}

// --------------------------------------------------------------------------------------------- tunnels
void UNSCarry::Visit(const FString& Id, const FString& Name, const FString& Map)
{
	if (Id.IsEmpty()) return;
	if (FNSStop* S = Stops.FindByPredicate([&](const FNSStop& X) { return X.Id == Id; }))
	{
		S->Name = Name;
		S->Map = Map;
		return;
	}
	Stops.Add({ Id, Name, Map });
}

const FNSStop* UNSCarry::FindStop(const FString& Id) const
{
	return Stops.FindByPredicate([&](const FNSStop& X) { return X.Id == Id; });
}

void UNSCarry::Go(UWorld* From, const FString& Map, const FString& ArriveId)
{
	if (!From) return;
	Save(From);
	ArriveAt = ArriveId;
	bArriving = !ArriveId.IsEmpty();
	UGameplayStatics::OpenLevel(From, FName(*Map));
}

void UNSCarry::Forget()
{
	// a clean start: nothing carried over, no grates visited, no heat
	bHave = false;
	Stops.Reset();
	Gone.Reset();
	Jobs.Reset();
	Photos.Reset();
	Heat = 0;
	ArriveAt.Reset();
	bArriving = false;
}

void UNSCarry::Warp(UWorld* From, const FString& Map, const FString& Name, const TArray<FString>& Cmds, bool bFresh)
{
	if (!From) return;
	if (bFresh) Forget();
	else { Save(From); ArriveAt.Reset(); bArriving = false; }
	WarpCmds = Cmds;
	WarpName = Name;
	bWarping = true;
	UGameplayStatics::OpenLevel(From, FName(*Map));
}

void UNSCarry::MarkGone(const AActor* A)
{
	// only things placed in the level have a name that's the same next time it loads
	if (!A || !A->IsNetStartupActor()) return;
	Gone.FindOrAdd(MapOf(A->GetWorld())).Add(A->GetName());
}

// --------------------------------------------------------------------------------------------- save
void UNSCarry::Save(UWorld* W)
{
	UNSStory* S = W ? W->GetSubsystem<UNSStory>() : nullptr;
	UNSQuests* Q = W ? W->GetSubsystem<UNSQuests>() : nullptr;
	if (!S) return;
	bHave = true;

	// leftovers you'd obviously take with you: a prize still lying on the floor, a Tape Light stuck to a wall
	TMap<FName, int32> Pocket = S->Items;
	TSet<ENSTool> Kit = S->OwnedTools;
	for (TActorIterator<ANSPickup> It(W); It; ++It)
	{
		if (!It->IsNetStartupActor()) Pocket.FindOrAdd(It->Item) += It->Count;
	}
	for (TActorIterator<ANSTapeLight> It(W); It; ++It) Kit.Add(ENSTool::TapeLight);

	Stage = S->Stage;
	MessCleaned = S->MessCleaned;
	Items = Pocket;
	Tools = Kit;
	Equipped = S->Equipped;
	Inbox = S->Inbox;
	Photos = S->Photos;
	// the photos were made by the janitor in this level: re-home them so they outlive it
	for (FNSPhoto& P : Photos)
	{
		if (P.Image && P.Image->GetOuter() != GetTransientPackage())
		{
			P.Image->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
		}
	}
	Posts = S->Posts;
	Followers = S->Followers;
	FollowerAccum = S->FollowerAccum;
	bGusGone = S->bGusGone;
	bTravelled = S->bTravelled;
	bTorchOn = S->bTorchOn;
	Orders = S->Orders;
	Flags = S->Flags;

	if (Q)
	{
		Cards.Reset();
		for (const FNSCard& C : Q->Cards) Cards.Add(C.Id, { (uint8)C.State, C.Photo, C.KnownAt, C.bPassed });
		Quests.Reset();
		for (const FNSQuestLine& L : Q->Quests) Quests.Add(L.Id, { L.bStarted, L.bOnBoard, L.bSolved, L.StartedAt });
		ConvosDone.Reset();
		for (const FNSConvo& C : Q->Convos) ConvosDone.Add(C.Id, C.State == FNSConvo::EState::Done);
		Contacts.Reset();
		for (const FNSContact& K : Q->Contacts) Contacts.Add(K.Id, { K.bSpotted, K.bMet, K.bCalled });
		Seq = Q->Seq;
	}
	for (TActorIterator<ANSMission> It(W); It; ++It)
	{
		Jobs.Add(It->Title, { (int32)It->Step, It->TimesCaught, It->HasPhoto(), It->Elapsed });
	}
}

// --------------------------------------------------------------------------------------------- restore
void UNSCarry::RestoreStory(UNSStory* S) const
{
	if (!S || !bHave) return;
	S->Stage = Stage;
	S->MessCleaned = MessCleaned;
	S->Items = Items;
	S->OwnedTools = Tools;
	S->Equipped = Equipped;
	S->Inbox = Inbox;
	S->Photos = Photos;
	S->Posts = Posts;
	S->Followers = Followers;
	S->FollowerAccum = FollowerAccum;
	S->bGusGone = bGusGone;
	S->bTravelled = bTravelled;
	S->bTorchOn = bTorchOn;
	S->Flags = Flags;
	// (orders carry their progress; ones added to the file since keep their fresh state)
	for (const FNSOrder& O : Orders)
	{
		const int32 I = S->FindOrder(O.Id);
		if (S->Orders.IsValidIndex(I)) { S->Orders[I].bGiven = O.bGiven; S->Orders[I].bDone = O.bDone; S->Orders[I].Cleaned = O.Cleaned; S->Orders[I].Total = O.Total; }
	}
	// night one's already over: don't show its end card (or leave for the bank) again
	S->bEndSeen = bTravelled && Stage == ENSStage::Done;
}

void UNSCarry::RestoreQuests(UNSQuests* Q) const
{
	if (!Q || !bHave) return;
	for (FNSCard& C : Q->Cards)
	{
		if (const FCard* F = Cards.Find(C.Id))
		{
			C.State = (ENSCardState)F->State;
			C.Photo = F->Photo;
			C.KnownAt = F->KnownAt;
			C.bPassed = F->bPassed;
		}
	}
	for (FNSQuestLine& L : Q->Quests)
	{
		if (const FQuest* F = Quests.Find(L.Id)) { L.bStarted = F->bStarted; L.bOnBoard = F->bOnBoard; L.bSolved = F->bSolved; L.StartedAt = F->StartedAt; }
	}
	for (FNSConvo& C : Q->Convos)
	{
		if (const bool* Done = ConvosDone.Find(C.Id); Done && *Done) C.State = FNSConvo::EState::Done;
	}
	for (FNSContact& K : Q->Contacts)
	{
		if (const FContact* F = Contacts.Find(K.Id)) { K.bSpotted = F->bSpotted; K.bMet = F->bMet; K.bCalled = F->bCalled; }
	}
	Q->Seq = Seq;
}

void UNSCarry::RestoreWorld(UWorld* W) const
{
	if (!W || !bHave) return;
	const TSet<FString>* G = Gone.Find(MapOf(W));
	TArray<AActor*> Kill;
	for (TActorIterator<AActor> It(W); It; ++It)
	{
		AActor* A = *It;
		if (G && A->IsNetStartupActor() && G->Contains(A->GetName()))
		{
			if (ANSVent* V = Cast<ANSVent>(A)) { V->OpenQuietly(); continue; }
			Kill.Add(A);
			continue;
		}
		// Gus went into the grinder: he isn't in the closet any more, and the scene's over
		if (bGusGone)
		{
			if (ANSSupervisor* P = Cast<ANSSupervisor>(A); P && P->bGus) Kill.Add(A);
			if (ANSScene* Sc = Cast<ANSScene>(A)) Sc->Step = ENSSceneStep::Done;
		}
	}
	for (AActor* A : Kill) A->Destroy();
}

void UNSCarry::AddHeat(const UObject* Ctx, int32 D, UNSStory* Say)
{
	UNSCarry* C = Get(Ctx);
	if (!C) return;
	const int32 Was = C->Heat;
	C->Heat = FMath::Clamp(C->Heat + D, 0, 5);
	if (!Say || C->Heat == Was) return;
	if (C->Heat > Was) Say->Toast(FString::Printf(TEXT("Heat %d/5: they're watching closer."), C->Heat), FLinearColor(1.f, .55f, .35f), 4.f);
	else Say->Toast(FString::Printf(TEXT("Heat %d/5: they're losing interest."), C->Heat), FLinearColor(.6f, .9f, 1.f), 4.f);
}
