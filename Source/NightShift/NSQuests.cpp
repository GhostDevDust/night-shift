#include "NSQuests.h"
#include "NightShift.h"
#include "NSStory.h"
#include "NSPlant.h"
#include "NSVoice.h"
#include "NSAssets.h"
#include "NSCarry.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

// The Tinfoil Hat (Dec 24: it used to do nothing): with it you hear conversations from much further off
static float GHatK = 1.f; // set each tick from the story's items (see UNSQuests::Tick)
static float HatK() { return GHatK; }
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

UNSQuests* UNSQuests::Get(const UObject* WorldContext)
{
	const UWorld* W = WorldContext ? WorldContext->GetWorld() : nullptr;
	return W ? W->GetSubsystem<UNSQuests>() : nullptr;
}

void UNSQuests::OnWorldBeginPlay(UWorld& World)
{
	Super::OnWorldBeginPlay(World);
	LoadAll();
	if (const UNSCarry* C = UNSCarry::Get(this)) C->RestoreQuests(this);
}

// --------------------------------------------------------------------------------------------- loading
void UNSQuests::LoadAll()
{
	const FString Dir = FPaths::ProjectDir() / TEXT("Data/quests");
	TArray<FString> Files;
	IFileManager::Get().FindFiles(Files, *(Dir / TEXT("*.json")), true, false);
	Files.Sort();
	for (const FString& F : Files) LoadFile(Dir / F);
	UE_LOG(LogNightShift, Log, TEXT("quests: %d questlines, %d cards, %d conversations from %s"), Quests.Num(), Cards.Num(), Convos.Num(), *Dir);
}

static FString QStr(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, const FString& Default = FString())
{
	FString S;
	return O.IsValid() && O->TryGetStringField(Key, S) ? S : Default;
}

static double QNum(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, double Default)
{
	double D = Default;
	return O.IsValid() && O->TryGetNumberField(Key, D) ? D : Default;
}

static TArray<FString> QStrs(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
{
	TArray<FString> Out;
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (O.IsValid() && O->TryGetArrayField(Key, Arr))
	{
		for (const TSharedPtr<FJsonValue>& V : *Arr) Out.Add(V->AsString());
	}
	return Out;
}

static TArray<TSharedPtr<FJsonObject>> QObjs(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
{
	TArray<TSharedPtr<FJsonObject>> Out;
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (O.IsValid() && O->TryGetArrayField(Key, Arr))
	{
		for (const TSharedPtr<FJsonValue>& V : *Arr) if (V.IsValid() && V->Type == EJson::Object) Out.Add(V->AsObject());
	}
	return Out;
}

void UNSQuests::LoadFile(const FString& Path)
{
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Path) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
	{
		UE_LOG(LogNightShift, Warning, TEXT("quests: can't read %s (bad JSON?)"), *Path);
		return;
	}
	// (Dec 31) "off_in": ["Lvl_Plant"]: not in these levels (night one keeps the story to the bare bones)
	for (const FString& Off : QStrs(Root, TEXT("off_in")))
		if (GetWorld() && GetWorld()->GetMapName().EndsWith(Off)) { UE_LOG(LogNightShift, Log, TEXT("quests: %s is off in %s"), *Path, *Off); return; }
	FNSQuestLine Q;
	Q.Id = QStr(Root, TEXT("id"), FPaths::GetBaseFilename(Path));
	Q.Title = QStr(Root, TEXT("title"), Q.Id);
	Q.Solved = QStr(Root, TEXT("solved"));
	for (const TSharedPtr<FJsonObject>& S : QObjs(Root, TEXT("objectives"))) Q.Steps.Add({ QStr(S, TEXT("until")), QStr(S, TEXT("text")) });

	for (const TSharedPtr<FJsonObject>& O : QObjs(Root, TEXT("cards")))
	{
		FNSCard C;
		C.Id = QStr(O, TEXT("id"));
		C.Quest = Q.Id;
		C.bPhoto = QStr(O, TEXT("kind"), TEXT("note")) == TEXT("photo");
		C.Text = QStr(O, TEXT("text"));
		C.Detail = QStr(O, TEXT("detail"));
		C.Found = QStr(O, TEXT("found"));
		C.Paper = QStr(O, TEXT("paper"), C.Paper);
		C.Ink = QStr(O, TEXT("ink"), C.Ink);
		C.Tilt = (float)QNum(O, TEXT("tilt"), 0.0);
		C.Links = QStrs(O, TEXT("links"));
		const TArray<TSharedPtr<FJsonValue>>* At = nullptr;
		if (O->TryGetArrayField(TEXT("at"), At) && At->Num() >= 2)
		{
			C.At = FVector2D((*At)[0]->AsNumber(), (*At)[1]->AsNumber());
			C.bHasAt = true;
		}
		const TSharedPtr<FJsonObject>* Learn = nullptr;
		if (O->TryGetObjectField(TEXT("learn"), Learn))
		{
			C.Heard = QStr(*Learn, TEXT("heard"));
			C.PhotoOf = QStr(*Learn, TEXT("photo"));
			C.PhotoRange = (float)QNum(*Learn, TEXT("range"), C.PhotoRange);
			C.After = QStr(*Learn, TEXT("after"));
			C.Seen = QStr(*Learn, TEXT("seen"));
			C.Talked = QStr(*Learn, TEXT("talked"));
			C.PassedOf = QStr(*Learn, TEXT("passed"));
			C.Read = QStr(*Learn, TEXT("read"));
		}
		if (C.Id.IsEmpty()) { UE_LOG(LogNightShift, Warning, TEXT("quests: a card in %s has no id"), *Path); continue; }
		Cards.Add(C);
	}

	for (const TSharedPtr<FJsonObject>& O : QObjs(Root, TEXT("conversations")))
	{
		FNSConvo C;
		C.Id = QStr(O, TEXT("id"));
		C.Quest = Q.Id;
		C.Speakers = QStrs(O, TEXT("speakers"));
		C.Names = QStrs(O, TEXT("names"));
		C.Requires = QStrs(O, TEXT("requires"));
		C.Hear = (float)QNum(O, TEXT("hear"), C.Hear);
		C.Spread = (float)QNum(O, TEXT("spread"), C.Spread);
		C.TooClose = QStr(O, TEXT("too_close"), C.TooClose);
		bool bFlag = false;
		if (O->TryGetBoolField(TEXT("direct"), bFlag)) C.bDirect = bFlag;
		if (O->TryGetBoolField(TEXT("manual"), bFlag)) C.bManual = bFlag;
		for (const TSharedPtr<FJsonObject>& L : QObjs(O, TEXT("lines"))) C.Lines.Add({ (int32)QNum(L, TEXT("who"), 0), QStr(L, TEXT("say")) });
		Convos.Add(C);
	}

	auto Lines = [](const TSharedPtr<FJsonObject>& O, const TCHAR* Key) {
		TArray<FNSContact::FLine> Out;
		for (const TSharedPtr<FJsonObject>& L : QObjs(O, Key)) Out.Add({ (int32)QNum(L, TEXT("who"), 0), QStr(L, TEXT("say")) });
		return Out;
	};
	for (const TSharedPtr<FJsonObject>& O : QObjs(Root, TEXT("contacts")))
	{
		FNSContact K;
		K.Id = QStr(O, TEXT("id"));
		K.Quest = Q.Id;
		K.Names = QStrs(O, TEXT("names"));
		K.Requires = QStrs(O, TEXT("requires"));
		K.Call = Lines(O, TEXT("call"));
		const TSharedPtr<FJsonObject>* Story = nullptr;
		if (O->TryGetObjectField(TEXT("story"), Story))
		{
			K.StoryCalled = QStr(*Story, TEXT("called"));
			K.StoryMet = QStr(*Story, TEXT("met"));
		}
		K.Spotted = Lines(O, TEXT("spotted"));
		K.Intro = Lines(O, TEXT("intro"));
		K.Company = Lines(O, TEXT("company"));
		K.Psst = QStrs(O, TEXT("psst"));
		K.Hello = QStrs(O, TEXT("hello"));
		K.Shrug = QStrs(O, TEXT("shrug"));
		K.Empty = QStrs(O, TEXT("empty"));
		for (const TSharedPtr<FJsonObject>& T : QObjs(O, TEXT("takes"))) K.Takes.Add({ QStr(T, TEXT("card")), Lines(T, TEXT("lines")) });
		if (K.Names.Num() == 0) K.Names.Add(TEXT("???"));
		Contacts.Add(K);
	}
	Quests.Add(Q);
}

int32 UNSQuests::FindCard(const FString& Id) const
{
	return Cards.IndexOfByPredicate([&](const FNSCard& C) { return C.Id == Id; });
}

int32 UNSQuests::FindQuest(const FString& Id) const
{
	return Quests.IndexOfByPredicate([&](const FNSQuestLine& Q) { return Q.Id == Id; });
}

int32 UNSQuests::FindContact(const FString& Id) const
{
	return Contacts.IndexOfByPredicate([&](const FNSContact& C) { return C.Id == Id; });
}

int32 UNSQuests::FindConvo(const FString& Id) const
{
	return Convos.IndexOfByPredicate([&](const FNSConvo& C) { return C.Id == Id; });
}

// --------------------------------------------------------------------------------------------- cards
void UNSQuests::Learn(int32 I, int32 Photo, bool bQuiet)
{
	if (!Cards.IsValidIndex(I) || Cards[I].State != ENSCardState::Hidden) return;
	FNSCard& C = Cards[I];
	C.State = ENSCardState::Known;
	C.Photo = Photo;
	C.KnownAt = ++Seq;
	const int32 Q = FindQuest(C.Quest);
	if (Quests.IsValidIndex(Q) && !Quests[Q].bStarted)
	{
		Quests[Q].bStarted = true;
		Quests[Q].StartedAt = C.KnownAt;
	}
	if (bQuiet) return;
	if (UNSStory* S = UNSStory::Get(this))
	{
		if (!C.Found.IsEmpty()) S->Toast(C.Found, FLinearColor(.7f, 1.f, .6f), 5.f);
		S->Toast(C.bPhoto ? FString(TEXT("Evidence! Pin it on your quest board."))
		                  : FString::Printf(TEXT("Mental note:  \"%s\""), *C.Text), FLinearColor(1.f, .85f, .3f), 5.f);
	}
	NS::Play2D(this, TEXT("S_Sparkle"), 0.5f, 0.8f);
}

TArray<int32> UNSQuests::Pending() const
{
	TArray<int32> Out;
	for (int32 i = 0; i < Cards.Num(); ++i) if (Cards[i].State == ENSCardState::Known) Out.Add(i);
	Out.StableSort([this](int32 A, int32 B) { return Cards[A].KnownAt < Cards[B].KnownAt; });
	return Out;
}

int32 UNSQuests::NumPinned() const
{
	int32 N = 0;
	for (const FNSCard& C : Cards) N += C.State == ENSCardState::Pinned ? 1 : 0;
	return N;
}

void UNSQuests::Pin(int32 I)
{
	if (!Cards.IsValidIndex(I) || Cards[I].State == ENSCardState::Pinned) return;
	Cards[I].State = ENSCardState::Pinned;
	// standing back and looking at it: what does it make you think of?
	for (int32 k = 0; k < Cards.Num(); ++k)
	{
		if (Cards[k].State == ENSCardState::Hidden && !Cards[k].After.IsEmpty() && Cards[k].After == Cards[I].Id) Learn(k, -1, true);
	}
	UpdateQuests();
}

void UNSQuests::UpdateQuests()
{
	for (FNSQuestLine& Q : Quests)
	{
		bool bAny = false, bAll = true;
		for (const FNSCard& C : Cards)
		{
			if (C.Quest != Q.Id) continue;
			bAny |= C.State == ENSCardState::Pinned;
			bAll &= C.State == ENSCardState::Pinned;
		}
		if (bAny && !Q.bOnBoard)
		{
			Q.bOnBoard = true;
			Banner = FString::Printf(TEXT("NEW QUEST:  %s"), *Q.Title);
			BannerT = 3.5f;
		}
		if (bAny && bAll && !Q.bSolved)
		{
			Q.bSolved = true;
			Banner = FString::Printf(TEXT("SOLVED:  %s"), *Q.Title);
			BannerT = 4.f;
		}
	}
}

void UNSQuests::OnPhoto(int32 Photo, const FVector& Eye, const FVector& Fwd, float HalfAngle, float RangeScale)
{
	UWorld* W = GetWorld();
	UNSStory* S = UNSStory::Get(this);
	if (!W) return;
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	const float Cone = FMath::Cos(FMath::DegreesToRadians(HalfAngle));
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		const FNSCard& C = Cards[i];
		if (C.State != ENSCardState::Hidden || C.PhotoOf.IsEmpty()) continue;
		const FName Tag(*C.PhotoOf);
		bool bGot = false;
		for (TActorIterator<AActor> It(W); It && !bGot; ++It)
		{
			if (!It->ActorHasTag(Tag)) continue;
			FVector Origin, Ext;
			It->GetActorBounds(true, Origin, Ext);
			// the middle and the top of it: either one in plain view counts
			for (const FVector& P : { Origin, Origin + FVector(0, 0, Ext.Z * 0.6f) })
			{
				const FVector To = P - Eye;
				const float D = To.Size();
				if (D > C.PhotoRange * RangeScale || D < 1.f || FVector::DotProduct(To / D, Fwd) < Cone)
				{
					UE_LOG(LogNightShift, Log, TEXT("photo %s: %s out of frame (%.0f cm, %.1f deg off, half %.1f)"), *C.Id, *It->GetActorLabel(), D, FMath::RadiansToDegrees(FMath::Acos(FVector::DotProduct(To / FMath::Max(D, 1.f), Fwd))), HalfAngle);
					continue;
				}
				FHitResult H;
				FCollisionQueryParams Q(TEXT("NSQuestPhoto"), true);
				if (Player) Q.AddIgnoredActor(Player);
				if (W->LineTraceSingleByChannel(H, Eye, P, ECC_Visibility, Q) && H.GetActor() != *It)
				{
					UE_LOG(LogNightShift, Log, TEXT("photo %s: %s blocked by %s"), *C.Id, *It->GetActorLabel(), H.GetActor() ? *H.GetActor()->GetActorLabel() : TEXT("?"));
					continue;
				}
				bGot = true;
				break;
			}
		}
		if (!bGot) continue;
		Learn(i, Photo);
		if (S && S->Photos.IsValidIndex(Photo))
		{
			S->Photos[Photo].Caption = C.Found.IsEmpty() ? C.Text : C.Found;
			S->ShowPhotoT = FMath::Max(S->ShowPhotoT, 4.5f);
		}
	}
}

FString UNSQuests::StepText(int32 QI) const
{
	if (!Quests.IsValidIndex(QI)) return FString();
	for (const FNSQuestLine::FStep& St : Quests[QI].Steps)
	{
		const int32 C = FindCard(St.Until);
		if (Cards.IsValidIndex(C) && Cards[C].State == ENSCardState::Hidden) return St.Text;
	}
	return FString();
}

FString UNSQuests::HudObjective() const
{
	const TArray<int32> P = Pending();
	if (P.Num() > 0)
	{
		const FNSCard& C = Cards[P[0]];
		const FString What = C.bPhoto ? FString(TEXT("the photo")) : FString::Printf(TEXT("\"%s\""), *C.Text);
		return P.Num() > 1 ? FString::Printf(TEXT("Pin %s (+%d more) on your quest board: the painting in your closet"), *What, P.Num() - 1)
		                   : FString::Printf(TEXT("Pin %s on your quest board: the painting in your closet"), *What);
	}
	// the questline you most recently got into
	int32 Best = INDEX_NONE;
	for (int32 i = 0; i < Quests.Num(); ++i)
	{
		if (!Quests[i].bOnBoard || Quests[i].bSolved) continue;
		if (Best == INDEX_NONE || Quests[i].StartedAt > Quests[Best].StartedAt) Best = i;
	}
	if (Best == INDEX_NONE) return FString();
	const FString Step = StepText(Best);
	return Step.IsEmpty() ? FString() : FString::Printf(TEXT("%s:  %s"), *Quests[Best].Title, *Step);
}

// --------------------------------------------------------------------------------------------- conversations
void UNSQuests::Tick(float Dt)
{
	SubT = FMath::Max(0.f, SubT - Dt);
	BannerT = FMath::Max(0.f, BannerT - Dt);
	{ const UNSStory* St = UNSStory::Get(this); const int32* Hat = St ? St->Items.Find(TEXT("TinfoilHat")) : nullptr; GHatK = Hat && *Hat > 0 ? 1.75f : 1.f; }
	for (FNSConvo& C : Convos) TickConvo(C, Dt);
	TickCalls(Dt);
}

bool UNSQuests::MetAll(const TArray<FString>& Requires) const
{
	for (const FString& R : Requires)
	{
		if (R == TEXT("opening"))
		{
			const UNSStory* S = UNSStory::Get(this);
			if (!S || !S->bGusGone) return false;
		}
		else if (R == TEXT("mop"))
		{
			const UNSStory* S = UNSStory::Get(this);
			if (!S || !S->HasMop()) return false;
		}
		else if (R.StartsWith(TEXT("item:")))
		{
			const UNSStory* S = UNSStory::Get(this);
			if (!S || S->Items.FindRef(FName(*R.Mid(5))) <= 0) return false;
		}
		else if (R.StartsWith(TEXT("order:")))
		{
			const UNSStory* S = UNSStory::Get(this);
			if (!S || !S->OrderDone(R.Mid(6))) return false;
		}
		else if (R.StartsWith(TEXT("flag:")))
		{
			const UNSStory* S = UNSStory::Get(this);
			if (!S || !S->Flags.Contains(R.Mid(5))) return false;
		}
		else if (R.StartsWith(TEXT("stage:")))
		{
			const UNSStory* S = UNSStory::Get(this);
			const int64 V = StaticEnum<ENSStage>()->GetValueByNameString(R.Mid(6));
			if (!S || V == INDEX_NONE || (int64)S->Stage < V) return false;
		}
		else if (R.StartsWith(TEXT("known:")) || R.StartsWith(TEXT("pinned:")))
		{
			const bool bPin = R.StartsWith(TEXT("pinned:"));
			const int32 I = FindCard(R.Mid(bPin ? 7 : 6));
			if (!Cards.IsValidIndex(I) || Cards[I].State == ENSCardState::Hidden) return false;
			if (bPin && Cards[I].State != ENSCardState::Pinned) return false;
		}
	}
	return true;
}

bool UNSQuests::ResolveSpeakers(FNSConvo& C)
{
	bool bAll = C.Who.Num() == C.Speakers.Num() && C.Speakers.Num() > 0;
	for (const TWeakObjectPtr<ANSSupervisor>& W : C.Who) bAll &= W.IsValid() && !W->IsGrabbed();
	if (bAll) return true;
	C.Who.Reset();
	for (const FString& N : C.Speakers)
	{
		ANSSupervisor* Found = nullptr;
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
		{
			if (It->Body.Equals(N, ESearchCase::IgnoreCase) || It->DisplayName.Equals(N, ESearchCase::IgnoreCase)) { Found = *It; break; }
		}
		if (!Found || Found->IsGrabbed()) { C.Who.Reset(); return false; }
		C.Who.Add(Found);
	}
	return C.Who.Num() > 0;
}

bool UNSQuests::Centre(const FNSConvo& C, FVector& Mid, float& Spread) const
{
	Mid = FVector::ZeroVector;
	Spread = 0.f;
	if (C.Who.Num() == 0) return false;
	for (const TWeakObjectPtr<ANSSupervisor>& W : C.Who) { if (!W.IsValid()) return false; Mid += W->GetActorLocation(); }
	Mid /= C.Who.Num();
	for (const TWeakObjectPtr<ANSSupervisor>& W : C.Who) Spread = FMath::Max(Spread, FVector::Dist2D(W->GetActorLocation(), Mid));
	return true;
}

void UNSQuests::StartConvo(int32 I)
{
	if (!Convos.IsValidIndex(I)) return;
	FNSConvo& C = Convos[I];
	if (!ResolveSpeakers(C)) { UE_LOG(LogNightShift, Warning, TEXT("quests: can't find the speakers for %s"), *C.Id); return; }
	C.State = FNSConvo::EState::Playing;
	UE_LOG(LogNightShift, Log, TEXT("conversation %s: start"), *C.Id);
	C.Line = -1;
	C.LineT = 0.f;
	C.Cool = 0.f;
}

void UNSQuests::FinishConvo(int32 I)
{
	if (Convos.IsValidIndex(I)) EndConvo(Convos[I], true);
}

void UNSQuests::TickConvo(FNSConvo& C, float Dt)
{
	if (C.State == FNSConvo::EState::Done) return;
	if (C.Cool > 0.f) { C.Cool -= Dt; return; }
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!P) return;
	FVector Mid;
	float Spread;

	if (C.State == FNSConvo::EState::Waiting)
	{
		C.CheckT -= Dt;
		if (C.CheckT > 0.f) return;
		C.CheckT = 0.25f;
		if (C.bManual || !Met(C)) { C.MetT = 0.f; return; }
		C.MetT += 0.25f;
		if (C.MetT < 4.f || bBoardOpen) return;          // let whatever just happened finish first
		if (Convos.ContainsByPredicate([](const FNSConvo& X) { return X.State == FNSConvo::EState::Playing; })) return;
		if (!ResolveSpeakers(C) || !Centre(C, Mid, Spread) || Spread > C.Spread) return;
		if (FVector::Dist2D(P->GetActorLocation(), Mid) > C.Hear * HatK() || FMath::Abs(P->GetActorLocation().Z - 92.f - Mid.Z) > 300.f) return;
		C.State = FNSConvo::EState::Playing;
		UE_LOG(LogNightShift, Log, TEXT("conversation %s: overheard"), *C.Id);
		C.Line = -1;
		C.LineT = 0.f;
		return;
	}

	// playing
	if (!ResolveSpeakers(C) || !Centre(C, Mid, Spread)) { EndConvo(C, false); return; }
	const float D = FVector::Dist2D(P->GetActorLocation(), Mid);
	if (D > C.Hear * 1.5f * HatK() || FMath::Abs(P->GetActorLocation().Z - 92.f - Mid.Z) > 400.f)
	{
		EndConvo(C, false, TEXT("...too far away to hear the rest."));
		return;
	}
	// right up in their faces: they clam up
	if (ANSSupervisor* Lead = C.bDirect ? nullptr : C.Who[0].Get())
	{
		const FVector To = (P->GetActorLocation() - Lead->GetActorLocation()).GetSafeNormal2D();
		if (D < 230.f && FVector::DotProduct(Lead->GetActorForwardVector().GetSafeNormal2D(), To) > 0.2f)
		{
			Lead->Say(C.TooClose, 3.f);
			Lead->Hold(2.f, P->GetActorLocation());
			EndConvo(C, false, TEXT("They clammed up. Listen from a bit further off."));
			C.Cool = 15.f;
			return;
		}
	}
	C.LineT -= Dt;
	if (C.LineT <= 0.f) SayLine(C);
}

void UNSQuests::SayLine(FNSConvo& C)
{
	C.Line++;
	if (C.Line >= C.Lines.Num()) { EndConvo(C, true); return; }
	const FNSConvo::FLine& L = C.Lines[C.Line];
	ANSSupervisor* Who = C.Who.IsValidIndex(L.Who) ? C.Who[L.Who].Get() : nullptr;
	// paced by the voice when there's a clip (Dec 31), else by how long it takes to read
	const float Read = FMath::Clamp(1.4f + L.Say.Len() * 0.058f, 2.6f, 6.5f);
	const float Secs = Who ? NSVoice::Hold(Who->VoiceId(), L.Say, Read) : Read;
	if (Who) Who->Say(L.Say, Secs - 0.15f);
	SubWho = C.Names.IsValidIndex(L.Who) ? C.Names[L.Who] : (Who ? Who->DisplayName : FString());
	SubLine = L.Say;
	SubT = Secs;
	C.LineT = Secs;
	// everyone stops and faces whoever's talking; the talker faces the others
	FVector Mid;
	float Spread;
	Centre(C, Mid, Spread);
	const APawn* Jp = UGameplayStatics::GetPlayerPawn(this, 0);
	for (int32 k = 0; k < C.Who.Num(); ++k)
	{
		ANSSupervisor* S = C.Who[k].Get();
		if (!S) continue;
		FVector Look = (k == L.Who || !Who) ? Mid + (Mid - S->GetActorLocation()) : Who->GetActorLocation();
		if (C.bDirect && Jp) Look = Jp->GetActorLocation();                                          // (talking to you)
		else if (C.Who.Num() == 1) Look = S->GetActorLocation() + S->GetActorForwardVector() * 100.f;   // (on the phone: as they were)
		S->Hold(Secs + 1.5f, Look);
	}
}

void UNSQuests::EndConvo(FNSConvo& C, bool bHeard, const FString& Why)
{
	UE_LOG(LogNightShift, Log, TEXT("conversation %s: %s at line %d%s%s"), *C.Id, bHeard ? TEXT("heard") : TEXT("broke off"), C.Line,
		Why.IsEmpty() ? TEXT("") : TEXT(": "), *Why);
	for (const TWeakObjectPtr<ANSSupervisor>& W : C.Who)
	{
		if (W.IsValid()) W->Hold(0.8f, W->GetActorLocation() + W->GetActorForwardVector() * 100.f);
	}
	SubT = FMath::Min(SubT, 1.2f);
	if (!bHeard)
	{
		C.State = FNSConvo::EState::Waiting;
		C.Line = -1;
		C.Cool = 10.f;
		if (!Why.IsEmpty())
		{
			if (UNSStory* S = UNSStory::Get(this)) S->Toast(Why, FLinearColor(1, 1, 1), 3.5f);
		}
		return;
	}
	C.State = FNSConvo::EState::Done;
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		if (Cards[i].Heard == C.Id) Learn(i);
	}
}

void UNSQuests::OnRead(const FString& ClueId)
{
	if (ClueId.IsEmpty()) return;
	for (int32 i = 0; i < Cards.Num(); ++i) if (Cards[i].Read == ClueId) Learn(i);
}

// --------------------------------------------------------------------------------------------- contacts
bool UNSQuests::ContactReady(int32 C) const
{
	return Contacts.IsValidIndex(C) && MetAll(Contacts[C].Requires);
}

bool UNSQuests::OnSeen(int32 C)
{
	if (!Contacts.IsValidIndex(C) || Contacts[C].bSpotted) return false;
	Contacts[C].bSpotted = true;
	for (int32 i = 0; i < Cards.Num(); ++i) if (Cards[i].Seen == Contacts[C].Id) Learn(i);
	return true;
}

void UNSQuests::OnTalked(int32 C)
{
	if (!Contacts.IsValidIndex(C)) return;
	Contacts[C].bMet = true;
	Contacts[C].bSpotted = true;
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		// talking to them counts as seeing them too
		if (Cards[i].Talked == Contacts[C].Id || Cards[i].Seen == Contacts[C].Id) Learn(i);
	}
	AdvanceStory(Contacts[C].StoryMet);
}

void UNSQuests::AdvanceStory(const FString& StageName)
{
	UNSStory* S = UNSStory::Get(this);
	if (!S || StageName.IsEmpty()) return;
	const int64 V = StaticEnum<ENSStage>()->GetValueByNameString(StageName);
	if (V == INDEX_NONE)
	{
		UE_LOG(LogNightShift, Warning, TEXT("quests: no story stage called %s"), *StageName);
		return;
	}
	if ((int64)S->Stage < V) S->SetStage((ENSStage)V);
}

void UNSQuests::TickCalls(float Dt)
{
	// a call is going: one line after another up the subtitles
	if (CallQ.Num() > 0 || CallT > 0.f)
	{
		CallT -= Dt;
		if (CallT <= 0.f && CallQ.Num() > 0)
		{
			const FNSContact::FLine L = CallQ[0];
			CallQ.RemoveAt(0);
			const FString Name = SpeakerName(CallFrom, L.Who);
			const FString Voice = NSVoice::VoiceFor(Name);
			const float Secs = NSVoice::Hold(Voice, L.Say, FMath::Max(2.5f, 0.055f * L.Say.Len() + 1.2f));
			Subtitle(Name, L.Say, Secs);
			if (NSVoice::Speak(this, Voice, L.Say, nullptr, 0.7f) < 0.f) NS::Play2D(this, TEXT("S_Psst"), 0.3f, L.Who == 1 ? 1.2f : 0.9f);
			CallT = Secs;
		}
		return;
	}
	// the first time a contact who calls is ready: give whatever just happened a moment, then they call
	const UNSStory* S = UNSStory::Get(this);
	const bool bBusy = bBoardOpen || (S && S->bPauseToasts)
		|| Convos.ContainsByPredicate([](const FNSConvo& C) { return C.State == FNSConvo::EState::Playing; });
	for (int32 i = 0; i < Contacts.Num(); ++i)
	{
		FNSContact& K = Contacts[i];
		if (K.bCalled || K.Call.Num() == 0) continue;
		if (!MetAll(K.Requires)) { K.CallWait = 0.f; continue; }
		K.CallWait += Dt;
		// (not over someone's overheard conversation, or while the HUD's away: the board, a grate, the tunnels)
		if (K.CallWait < 4.f || bBusy) continue;
		K.bCalled = true;
		CallFrom = i;
		CallQ = K.Call;
		CallT = 0.f;
		AdvanceStory(K.StoryCalled);
		break;
	}
}

TArray<FNSContact::FLine> UNSQuests::PassAlong(int32 C, int32 Card, bool& bUseful)
{
	bUseful = false;
	TArray<FNSContact::FLine> Out;
	if (!Contacts.IsValidIndex(C) || !Cards.IsValidIndex(Card)) return Out;
	FNSContact& K = Contacts[C];
	const FNSContact::FTake* T = K.Takes.FindByPredicate([&](const FNSContact::FTake& X) { return X.Card == Cards[Card].Id; });
	if (!T)
	{
		Out.Add({ 0, K.Shrug.Num() > 0 ? K.Shrug[FMath::RandRange(0, K.Shrug.Num() - 1)] : FString(TEXT("Hm.")) });
		return Out;
	}
	bUseful = true;
	Out = T->Lines;
	if (!Cards[Card].bPassed)
	{
		Cards[Card].bPassed = true;
		// word gets around
		if (UNSStory* S = UNSStory::Get(this)) S->FollowerAccum += 4.f;
	}
	for (int32 i = 0; i < Cards.Num(); ++i) if (Cards[i].PassedOf == Cards[Card].Id) Learn(i);
	return Out;
}

FString UNSQuests::SpeakerName(int32 C, int32 Who) const
{
	if (!Contacts.IsValidIndex(C)) return TEXT("???");
	const TArray<FString>& N = Contacts[C].Names;
	return N.IsValidIndex(Who) ? N[Who] : (N.Num() > 0 ? N[0] : FString(TEXT("???")));
}

void UNSQuests::Subtitle(const FString& Who, const FString& Line, float Secs)
{
	SubWho = Who;
	SubLine = Line;
	SubT = Secs;
}
