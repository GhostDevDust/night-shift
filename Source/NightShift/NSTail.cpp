#include "NSTail.h"
#include "NSChase.h"
#include "NSVoice.h"
#include "NSAssets.h"
#include "NSCharacter.h"
#include "NSPlant.h"
#include "NSQuests.h"
#include "NSStory.h"
#include "NSCarry.h"
#include "NightShift.h"
#include "Components/CapsuleComponent.h"
#include "Dom/JsonObject.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

// ============================================================================================ spots you walk up to
ANSProxSpot::ANSProxSpot()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

float ANSProxSpot::ScoreAt(const FVector& P, const FVector& Eye, const FVector& Dir, const ANSCharacter* By) const
{
	if (!By) return 0.f;
	const float D = FVector::Dist2D(By->GetActorLocation(), P);
	if (D > Reach || FMath::Abs(By->GetActorLocation().Z - P.Z) > 400.f) return 0.f;
	const FVector To = (P - Eye).GetSafeNormal();
	const float Dot = FVector::DotProduct(Dir, To);
	if (Dot < 0.35f && D > 70.f) return 0.f;
	return FMath::Max(0.05f, Dot) * (1.f - 0.5f * D / Reach);
}

float ANSProxSpot::FocusScore(const ANSCharacter* By, const FVector& Eye, const FVector& Dir) const
{
	return ScoreAt(GetActorTransform().TransformPosition(FocusAt), Eye, Dir, By);
}

// ============================================================================================ blending in
ANSBlendSpot::ANSBlendSpot()
{
	Reach = 150.f;
}

FVector ANSBlendSpot::StandPoint() const
{
	FVector P = GetActorTransform().TransformPosition(Stand);
	P.Z = GetActorLocation().Z + 92.f;
	return P;
}

FVector ANSBlendSpot::LeavePoint() const
{
	FVector P = GetActorTransform().TransformPosition(LeaveAt);
	P.Z = GetActorLocation().Z + 92.f;
	return P;
}

FText ANSBlendSpot::GetPrompt(ANSCharacter* By) const
{
	return FText::FromString(By && By->BlendSpot() == this ? FString(TEXT("Stop")) : Prompt);
}

bool ANSBlendSpot::CanInteract(ANSCharacter* By) const
{
	return By && (!By->IsBlending() || By->BlendSpot() == this) && !By->IsInLocker();
}

void ANSBlendSpot::Interact(ANSCharacter* By)
{
	if (!By) return;
	if (By->BlendSpot() == this) By->StopBlending();
	else By->BlendIn(this);
}

// ============================================================================================ ladders
ANSLadder::ANSLadder()
{
	PrimaryActorTick.bCanEverTick = true;
	Reach = 160.f;
}

bool ANSLadder::IsUp(const ANSCharacter* By) const
{
	return By && By->GetActorLocation().Z > FootPoint().Z + 300.f;
}

float ANSLadder::FocusScore(const ANSCharacter* By, const FVector& Eye, const FVector& Dir) const
{
	if (!By || ClimbT >= 0.f) return 0.f;
	if (IsUp(By)) return ScoreAt(Hole.IsNearlyZero() ? Top : Hole, Eye, Dir, By);
	if (bNoBottom) return 0.f;
	return ScoreAt(FootPoint() + FVector(0, 0, 130.f), Eye, Dir, By);
}

FText ANSLadder::GetPrompt(ANSCharacter* By) const
{
	if (IsUp(By) && bLockedUntilEscape)
	{
		const ANSMission* M = ANSMission::Get(this);
		if (!M || M->Step < ENSMissionStep::Escape) return FText::FromString(TEXT("A manhole. Rusted shut (for now)"));
	}
	return FText::FromString(IsUp(By) ? DownPrompt : UpPrompt);
}

bool ANSLadder::CanInteract(ANSCharacter* By) const
{
	return By && ClimbT < 0.f && !By->IsBlending();
}

void ANSLadder::Interact(ANSCharacter* By)
{
	if (!By) return;
	const bool bUp = !IsUp(By);
	if (!bUp && bLockedUntilEscape)
	{
		const ANSMission* M = ANSMission::Get(this);
		if (!M || M->Step < ENSMissionStep::Escape)
		{
			if (UNSStory* S = UNSStory::Get(this)) S->Toast(TEXT("It won't budge. Not from up here."), FLinearColor(1, 1, 1), 2.5f);
			return;
		}
	}
	Climb(By, bUp);
}

void ANSLadder::Climb(ANSCharacter* By, bool bUp)
{
	if (!By || ClimbT >= 0.f) return;
	ClimbT = 0.f;
	bGoingUp = bUp;
	bMoved = false;
	Climber = By;
	By->bInputLocked = true;
	if (By->bIsCrouched) By->UnCrouch();
	NS::Play2D(this, TEXT("S_Clank"), 0.5f, bUp ? 0.8f : 0.7f);
}

void ANSLadder::Tick(float Dt)
{
	Super::Tick(Dt);
	if (ClimbT < 0.f) return;
	ClimbT += Dt;
	UNSStory* S = UNSStory::Get(this);
	ANSCharacter* J = Climber.Get();
	// rungs, a scrape of the cover, and you're out (a fade either side)
	if (!bMoved && ClimbT > 0.55f && J)
	{
		bMoved = true;
		const FVector To = bGoingUp ? Top : FootPoint();
		const float Yaw = bGoingUp ? TopYaw : BottomYaw;
		J->SetActorLocation(To + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
		J->GetCharacterMovement()->StopMovementImmediately();
		if (AController* C = J->GetController()) C->SetControlRotation(FRotator(bGoingUp ? 0.f : -10.f, Yaw, 0));
		NS::Play2D(this, TEXT("S_Clank"), 0.45f, bGoingUp ? 0.55f : 0.9f);
	}
	const float Black = ClimbT < 0.55f ? FMath::Clamp(ClimbT / 0.4f, 0.f, 1.f) : FMath::Clamp(1.f - (ClimbT - 0.75f) / 0.5f, 0.f, 1.f);
	if (S) { S->Blackout = Black; S->BlackoutText = FString(); }
	if (ClimbT > 1.3f)
	{
		ClimbT = -1.f;
		if (S) S->Blackout = 0.f;
		if (J) J->bInputLocked = false;
	}
}

// ============================================================================================ the tail job
static FString JStr(const TSharedPtr<FJsonObject>& O, const TCHAR* K, const FString& D = FString())
{
	FString S;
	return O.IsValid() && O->TryGetStringField(K, S) ? S : D;
}

static double JNum(const TSharedPtr<FJsonObject>& O, const TCHAR* K, double D)
{
	double V = D;
	return O.IsValid() && O->TryGetNumberField(K, V) ? V : D;
}

static bool JBool(const TSharedPtr<FJsonObject>& O, const TCHAR* K, bool D = false)
{
	bool V = D;
	return O.IsValid() && O->TryGetBoolField(K, V) ? V : D;
}

static TArray<TSharedPtr<FJsonValue>> JArr(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	return O.IsValid() && O->TryGetArrayField(K, A) ? *A : TArray<TSharedPtr<FJsonValue>>();
}

/** [x, y] or [x, y, yaw] -> a point on the floor (and the yaw, if there is one). */
static bool JPoint(const TSharedPtr<FJsonValue>& V, FVector& P, float* Yaw = nullptr)
{
	if (!V.IsValid() || V->Type != EJson::Array) return false;
	const TArray<TSharedPtr<FJsonValue>>& A = V->AsArray();
	if (A.Num() < 2) return false;
	P = FVector(A[0]->AsNumber(), A[1]->AsNumber(), 0.f);
	if (Yaw) *Yaw = A.Num() > 2 ? (float)A[2]->AsNumber() : 0.f;
	return true;
}

static bool JPointField(const TSharedPtr<FJsonObject>& O, const TCHAR* K, FVector& P, float* Yaw = nullptr)
{
	const TSharedPtr<FJsonValue> V = O.IsValid() ? O->TryGetField(K) : nullptr;
	return JPoint(V, P, Yaw);
}

static TArray<FVector> JPath(const TSharedPtr<FJsonObject>& O, const TCHAR* K)
{
	TArray<FVector> Out;
	for (const TSharedPtr<FJsonValue>& V : JArr(O, K)) { FVector P; if (JPoint(V, P)) Out.Add(P); }
	return Out;
}

ANSTailJob::ANSTailJob()
{
	Title = TEXT("THE TAIL");
	Contact = TEXT("tailjob");
	BossName = TEXT("Chet Sterling");
}

ANSTailJob* ANSTailJob::GetTail(const UObject* Ctx)
{
	return Cast<ANSTailJob>(ANSMission::Get(Ctx));
}

void ANSTailJob::Load()
{
	if (bLoaded) return;
	bLoaded = true;
	const FString Path = FPaths::ProjectDir() / TEXT("Data/jobs") / (Script + TEXT(".json"));
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path)) { UE_LOG(LogNightShift, Warning, TEXT("tail: no %s"), *Path); return; }
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid()) { UE_LOG(LogNightShift, Warning, TEXT("tail: bad json %s"), *Path); return; }
	Target = JStr(Root, TEXT("target"), Target);
	TargetName = JStr(Root, TEXT("target_name"), TargetName);
	BossName = TargetName;
	Briefing = JStr(Root, TEXT("contact"), Contact);
	Contact = Briefing;
	SightRange = JNum(Root, TEXT("sight"), SightRange);
	SightAngle = JNum(Root, TEXT("angle"), SightAngle);
	Close = JNum(Root, TEXT("close"), Close);
	LoseDist = JNum(Root, TEXT("lose"), LoseDist);
	LoseSecs = JNum(Root, TEXT("lose_secs"), LoseSecs);
	Hear = JNum(Root, TEXT("hear"), Hear);
	for (const TSharedPtr<FJsonValue>& V : JArr(Root, TEXT("evidence")))
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		Evidence.Add(JStr(O, TEXT("card")));
		EvidenceText.Add(JStr(O, TEXT("text")));
	}
	for (const TSharedPtr<FJsonValue>& V : JArr(Root, TEXT("beats")))
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		FNSTailBeat B;
		B.Id = JStr(O, TEXT("id"));
		B.Go = JPath(O, TEXT("go"));
		B.Speed = JNum(O, TEXT("speed"), 110.0);
		JPointField(O, TEXT("face"), B.Face);
		B.Check = JNum(O, TEXT("check"), 0.0);
		JPointField(O, TEXT("look"), B.Look);
		B.bMirror = JBool(O, TEXT("mirror"));
		B.WaitNear = JNum(O, TEXT("wait_near"), 0.0);
		B.Hold = JNum(O, TEXT("hold"), 0.0);
		B.Card = JStr(O, TEXT("card"));
		B.bStakeout = JBool(O, TEXT("stakeout"));
		B.bLoop = JBool(O, TEXT("loop"));
		B.CheckEvery = JNum(O, TEXT("check_every"), 0.0);
		B.bKeepTag = JBool(O, TEXT("keep_tag"));
		const TArray<TSharedPtr<FJsonValue>> Tag = JArr(O, TEXT("tag"));
		if (Tag.Num() == 2) { B.TagWho = Tag[0]->AsString(); B.Tag = Tag[1]->AsString(); }
		B.bHasStart = JPointField(O, TEXT("start"), B.Start, &B.StartYaw);
		B.bHasCp = JPointField(O, TEXT("checkpoint"), B.Cp, &B.CpYaw);
		for (const TSharedPtr<FJsonValue>& L : JArr(O, TEXT("lines")))
		{
			const TSharedPtr<FJsonObject> LO = L->AsObject();
			B.Lines.Add({ JStr(LO, TEXT("who"), Target), JStr(LO, TEXT("say")) });
		}
		for (const TSharedPtr<FJsonValue>& L : JArr(O, TEXT("others")))
		{
			const TSharedPtr<FJsonObject> LO = L->AsObject();
			FNSTailBeat::FOther Ot;
			Ot.Who = JStr(LO, TEXT("who"));
			Ot.Go = JPath(LO, TEXT("go"));
			Ot.Speed = JNum(LO, TEXT("speed"), 110.0);
			JPointField(LO, TEXT("face"), Ot.Face);
			B.Others.Add(Ot);
		}
		Beats.Add(B);
	}
	UE_LOG(LogNightShift, Log, TEXT("tail: %d beats, %d pieces of evidence from %s"), Beats.Num(), Evidence.Num(), *Path);
}

void ANSTailJob::BeginPlay()
{
	Load();         // (the contact id comes from the script: before the mission looks it up)
	Super::BeginPlay();
	Tgt = Person(Target);
	// the route moves him, nothing else: no patrol (a person placed without one walks back to where he started)
	if (Tgt.IsValid()) { Tgt->Waypoints.Reset(); }
	else { UE_LOG(LogNightShift, Warning, TEXT("tail: nobody called %s here"), *Target); }
	if (Step >= ENSMissionStep::Escape)
	{
		// been here and got it all (through the tunnels): the set's still going, nobody's following anybody
		for (int32 i = 0; i < Beats.Num(); ++i) if (Beats[i].bStakeout) { JumpTo(i); break; }
		return;
	}
	StartBeat(0);
}

void ANSTailJob::StartJob()
{
	if (UNSStory* S = UNSStory::Get(this))
	{
		S->OwnedTools.Add(ENSTool::Mop);
		S->OwnedTools.Add(ENSTool::Polaroid);
		S->Equip(ENSTool::Polaroid);
		S->bGusGone = true;
		S->Toast(TEXT("Night three. Under Main Street, 3 AM."), FLinearColor(1.f, .85f, .3f), 5.f);
	}
}

ANSSupervisor* ANSTailJob::Person(const FString& Body)
{
	if (const TWeakObjectPtr<ANSSupervisor>* P = People.Find(Body); P && P->IsValid()) return P->Get();
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
	{
		bool bMatch = It->Body == Body || It->DisplayName == Body;
#if WITH_EDITOR
		bMatch |= It->GetActorLabel(false) == Body;
#endif
		if (bMatch) { People.Add(Body, *It); return *It; }
	}
	return nullptr;
}

int32 ANSTailJob::FindBeat(const FString& Id) const
{
	for (int32 i = 0; i < Beats.Num(); ++i) if (Beats[i].Id == Id) return i;
	return INDEX_NONE;
}

bool ANSTailJob::HasEvidence() const
{
	const UNSQuests* Q = UNSQuests::Get(this);
	if (!Q || Evidence.Num() == 0) return false;
	for (const FString& Id : Evidence)
	{
		const int32 C = Q->FindCard(Id);
		if (!Q->Cards.IsValidIndex(C) || Q->Cards[C].State == ENSCardState::Hidden) return false;
	}
	return true;
}

void ANSTailJob::ClearTags(bool bAll)
{
	for (int32 i = TagsOn.Num() - 1; i >= 0; --i)
	{
		const bool bKeep = !bAll && TagsOn[i].Value.ToString().StartsWith(TEXT("keep|"));
		if (bKeep) continue;
		if (AActor* A = TagsOn[i].Key.Get())
		{
			FString T = TagsOn[i].Value.ToString();
			T.RemoveFromStart(TEXT("keep|"));
			A->Tags.Remove(FName(*T));
		}
		TagsOn.RemoveAt(i);
	}
}

void ANSTailJob::StartBeat(int32 B)
{
	if (!Beats.IsValidIndex(B)) return;
	Beat = B;
	const FNSTailBeat& Bt = Beats[B];
	ClearTags(false);
	if (!Bt.Tag.IsEmpty())
	{
		if (ANSSupervisor* P = Person(Bt.TagWho))
		{
			P->Tags.AddUnique(FName(*Bt.Tag));
			TagsOn.Add({ P, FName(*((Bt.bKeepTag ? TEXT("keep|") : TEXT("")) + Bt.Tag)) });
		}
	}
	if (Bt.bStakeout)
	{
		bStakeout = true;
		if (Bt.bHasCp) { StakeoutCp = Bt.Cp; StakeoutCpYaw = Bt.CpYaw; }
	}
	for (const FNSTailBeat::FOther& O : Bt.Others)
	{
		ANSSupervisor* P = Person(O.Who);
		if (!P) continue;
		if (O.Go.Num() > 0) { P->Waypoints.Reset(); P->ScriptGo(O.Go, O.Speed); }     // (and stays there after)
		else if (!O.Face.IsNearlyZero()) P->Hold(5.f, O.Face);
	}
	ANSSupervisor* T = Tgt.Get();
	LineIdx = -1;
	LinesHeard = 0;
	LoopCheckT = 0.f;
	NextCheckT = Bt.CheckEvery > 0.f ? Bt.CheckEvery : 0.f;
	if (T && Bt.Go.Num() > 0)
	{
		CameFrom = T->GetActorLocation();
		T->ScriptGo(Bt.Go, Bt.Speed);
		Stage = EBeatStage::Walking;
	}
	else Stage = EBeatStage::Facing;
	StageT = 0.f;
	if (Stage == EBeatStage::Facing && T && !Bt.Face.IsNearlyZero()) { T->Hold(0.8f, Bt.Face); StageT = 0.8f; }
}

void ANSTailJob::SayLine(const FNSTailBeat::FLine& L)
{
	ANSSupervisor* P = Person(L.Who);
	const float Read = FMath::Clamp(1.4f + L.Say.Len() * 0.058f, 2.6f, 6.5f);
	const float Secs = P ? NSVoice::Hold(P->VoiceId(), L.Say, Read) : Read;
	LineT = Secs;
	if (!P) return;
	P->Say(L.Say, Secs - 0.15f);
	// whoever's not talking looks at whoever is (the target keeps to what he's facing, if anything)
	const FNSTailBeat& Bt = Beats[Beat];
	if (P == Tgt.Get()) { if (!Bt.Face.IsNearlyZero() && !Bt.bMirror) P->Hold(Secs + 0.3f, Bt.Face); }
	else if (ANSSupervisor* T = Tgt.Get()) { P->Hold(Secs + 0.3f, T->GetActorLocation()); }
	const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
	if (J && FVector::Dist(J->GetActorLocation(), P->GetActorLocation()) < Hear)
	{
		if (UNSQuests* Q = UNSQuests::Get(this)) Q->Subtitle(P->DisplayName, L.Say, Secs);
		++LinesHeard;
	}
}

void ANSTailJob::TickBeat(float Dt)
{
	if (!Beats.IsValidIndex(Beat)) return;
	const FNSTailBeat& Bt = Beats[Beat];
	ANSSupervisor* T = Tgt.Get();
	if (!T) return;
	StageT -= Dt;
	switch (Stage)
	{
	case EBeatStage::Walking:
		if (T->ScriptDone())
		{
			Stage = EBeatStage::Facing;
			StageT = 0.f;
			if (!Bt.Face.IsNearlyZero()) { T->Hold(0.9f, Bt.Face); StageT = 0.9f; }
		}
		break;
	case EBeatStage::Facing:
		if (StageT > 0.f) break;
		if (Bt.WaitNear > 0.f) { Stage = EBeatStage::Waiting; break; }
		[[fallthrough]];
	case EBeatStage::Waiting:
		if (Stage == EBeatStage::Waiting)
		{
			const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
			if (!J || !bOnStreet || FVector::Dist2D(J->GetActorLocation(), T->GetActorLocation()) > Bt.WaitNear)
			{
				// pace a little while he waits (on the phone)
				if (!T->IsHolding() && !Bt.Face.IsNearlyZero()) T->Hold(2.f, Bt.Face);
				break;
			}
		}
		if (Bt.Check > 0.f)
		{
			// a beat's pause (he stops, and you can see it coming), then he turns and looks back
			Stage = EBeatStage::Checking;
			CheckTurnAt = Bt.Check;
			StageT = Bt.Check + 0.55f;
			T->Hold(0.55f, T->GetActorLocation() + T->GetActorForwardVector() * 200.f);
			break;
		}
		Stage = EBeatStage::Talking;
		LineT = 0.f;
		break;
	case EBeatStage::Checking:
	{
		if (StageT < CheckTurnAt && !T->IsHolding() && StageT > 0.f)
		{
			FVector Back = Bt.Look;
			if (Back.IsNearlyZero())
			{
				const FVector Dir = (CameFrom - T->GetActorLocation()).GetSafeNormal2D();
				Back = T->GetActorLocation() + (Dir.IsNearlyZero() ? -T->GetActorForwardVector() : Dir) * 1500.f;
			}
			T->Hold(StageT, Back);
		}
		if (StageT <= 0.f) { Stage = EBeatStage::Talking; LineT = 0.f; }
		break;
	}
	case EBeatStage::Talking:
		LineT -= Dt;
		if (LineT > 0.f) break;
		if (++LineIdx < Bt.Lines.Num()) { SayLine(Bt.Lines[LineIdx]); break; }
		// heard enough of it: a mental note
		if (!Bt.Card.IsEmpty() && Bt.Lines.Num() > 0 && LinesHeard * 2 >= Bt.Lines.Num())
		{
			if (UNSQuests* Q = UNSQuests::Get(this))
			{
				const int32 C = Q->FindCard(Bt.Card);
				if (Q->Cards.IsValidIndex(C) && Q->Cards[C].State == ENSCardState::Hidden) Q->Learn(C);
			}
		}
		Stage = EBeatStage::Holding;
		StageT = Bt.Hold;
		if (Bt.bMirror && !Bt.Face.IsNearlyZero()) T->Hold(Bt.Hold + 0.2f, Bt.Face);
		break;
	case EBeatStage::Holding:
		if (StageT > 0.f) break;
		if (Bt.bLoop) { Stage = EBeatStage::Talking; LineIdx = -1; LinesHeard = 0; LineT = 0.f; break; }
		if (Beats.IsValidIndex(Beat + 1)) StartBeat(Beat + 1);
		else Stage = EBeatStage::Next;
		break;
	default: break;
	}
	// a stakeout: now and then he looks round toward where you'd be watching from
	if (Bt.CheckEvery > 0.f && (Stage == EBeatStage::Talking || Stage == EBeatStage::Holding))
	{
		LoopCheckT = FMath::Max(0.f, LoopCheckT - Dt);
		NextCheckT -= Dt;
		if (NextCheckT <= 0.f && LineT < 0.3f)
		{
			NextCheckT = Bt.CheckEvery * FMath::FRandRange(0.8f, 1.25f);
			LoopCheckT = 2.8f;
			T->Hold(2.8f, Bt.Look.IsNearlyZero() ? T->GetActorLocation() - T->GetActorForwardVector() * 1000.f : Bt.Look);
		}
	}
}

float ANSTailJob::Visibility(ANSCharacter* J, bool& bLooking) const
{
	bLooking = IsLookingBack();
	const ANSSupervisor* T = Tgt.Get();
	if (!T || !J || bGuardsBlind || J->IsHiddenFromGuards()) return 0.f;
	const FVector Eye = T->EyePoint();
	const FVector Head = J->GetActorLocation() + FVector(0, 0, J->bIsCrouched ? 10.f : 45.f);
	const FVector To = Head - Eye;
	const float D = To.Size();
	FVector Gaze = T->GazeDir();
	float Range = SightRange, Angle = SightAngle;
	if (IsMirror()) { Gaze = -Gaze; Range = 1700.f; Angle = 34.f; }     // the shop window shows him what's behind
	else if (!bLooking) { Range = 1500.f; Angle = 42.f; }               // walking along: only what's ahead of him
	float Vis = 0.f;
	if (D < Range)
	{
		const float Cos = FVector::DotProduct(Gaze, To.GetSafeNormal2D());
		const float Edge = FMath::Cos(FMath::DegreesToRadians(Angle));
		if (Cos > Edge)
		{
			FHitResult H;
			FCollisionQueryParams QP(TEXT("NSTailLOS"), false, T);
			QP.AddIgnoredActor(J);
			if (!GetWorld()->LineTraceSingleByChannel(H, Eye, Head, ECC_Visibility, QP))
			{
				const float Centre = FMath::Clamp((Cos - Edge) / (1.f - Edge) * 1.6f, 0.35f, 1.f);
				Vis = FMath::Pow(1.f - D / Range, 1.2f) * Centre;      // far off, a figure standing still is nobody
			}
		}
	}
	// right behind him: he hears you (running especially)
	const float D2 = FVector::Dist2D(J->GetActorLocation(), T->GetActorLocation());
	const float Spd = J->GetVelocity().Size2D();
	if (D2 < 330.f && Spd > 60.f) Vis = FMath::Max(Vis, Spd > 420.f ? 0.55f : 0.2f);
	if (Vis <= 0.f) return 0.f;
	// what you look like you're doing
	float K = 1.f;
	if (const ANSBlendSpot* B = J->BlendSpot()) K *= B->Cover;
	else
	{
		K *= Spd > 60.f ? (Spd > 420.f ? 1.7f : 1.f) : 0.45f;      // standing still is much less noticeable
		if (J->bIsCrouched) K *= 0.6f;
		if (J->IsLensUp()) K *= 1.6f;                              // ...unless you're pointing a camera at him
		// a passer-by between you, or beside you: you're one of a crowd
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
		{
			if (*It == T || It->bGuard || It->bBoss) continue;
			if (FVector::Dist2D(It->GetActorLocation(), J->GetActorLocation()) < 180.f) { K *= 0.55f; break; }
		}
	}
	if (D2 < Close) K *= 2.2f;
	if (!bLooking) K *= 0.5f;
	return Vis * K;
}

void ANSTailJob::TickWatch(float Dt, ANSCharacter* J)
{
	ANSSupervisor* T = Tgt.Get();
	if (!T || !J) return;
	bool bLooking = false;
	const float Vis = Visibility(J, bLooking);
	if (Vis > 0.f)
	{
		Suspicion += Dt * (0.05f + 0.9f * Vis);
		SinceSeenT = 0.f;
	}
	else
	{
		SinceSeenT += Dt;
		if (SinceSeenT > 3.f) Suspicion -= Dt * 0.05f;
	}
	Suspicion = FMath::Clamp(Suspicion, 0.f, 1.f);
	BarkT -= Dt;
	if (Suspicion >= 1.f)
	{
		static const TCHAR* Lines[] = { TEXT("Are you FOLLOWING me?!"), TEXT("You! Yes, YOU. Stop following me!"), TEXT("I know you're there. Beat it, pal.") };
		T->Say(Lines[FMath::RandRange(0, 2)], 3.f);
		T->Hold(2.f, J->GetActorLocation());
		++TimesMade;
		UNSCarry::AddHeat(this, 1, UNSStory::Get(this));
		Fail(TEXT("HE MADE YOU"));
		return;
	}
	if (Suspicion > 0.72f && Wary < 2)
	{
		Wary = 2;
		static const TCHAR* Lines[] = { TEXT("...is somebody there?"), TEXT("Hello? Who's that?"), TEXT("Hm. Funny. Very funny.") };
		T->Say(Lines[FMath::RandRange(0, 2)], 2.5f);
		T->Hold(2.2f, J->GetActorLocation());
		if (Stage == EBeatStage::Checking) StageT = FMath::Max(StageT, 1.5f);      // ...and he keeps looking
		NS::Play(this, TEXT("S_Boop"), T->EyePoint(), 0.45f, 1.3f, 2500.f);
	}
	else if (Suspicion > 0.38f && Wary < 1)
	{
		Wary = 1;
		static const TCHAR* Lines[] = { TEXT("Hm?"), TEXT("...?"), TEXT("Huh.") };
		T->Say(Lines[FMath::RandRange(0, 2)], 1.8f);
		if (bLooking) T->Hold(FMath::Max(1.2f, StageT), J->GetActorLocation());
	}
	else if (Suspicion < 0.15f) Wary = 0;
}

void ANSTailJob::Fail(const FString& Why)
{
	if (FailT >= 0.f) return;
	FailT = 0.f;
	FailWhy = Why;
	NS::Play2D(this, TEXT("S_Boop"), 0.7f, 0.55f);
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0))) J->bInputLocked = true;
}

int32 ANSTailJob::RestartBeat() const
{
	for (int32 i = FMath::Min(Beat, Beats.Num() - 1); i >= 0; --i) if (Beats[i].bHasStart) return i;
	return 0;
}

void ANSTailJob::Restart()
{
	const int32 B = RestartBeat();
	int32 Cp = INDEX_NONE;
	for (int32 i = FMath::Min(Beat, Beats.Num() - 1); i >= 0; --i) if (Beats[i].bHasCp) { Cp = i; break; }
	if (ANSSupervisor* T = Tgt.Get(); T && Beats.IsValidIndex(B) && Beats[B].bHasStart) T->PlaceAt(Beats[B].Start, Beats[B].StartYaw);
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)))
	{
		J->StopBlending();
		J->LeaveHide();
		J->UnCrouch();
		if (Beats.IsValidIndex(Cp))
		{
			J->SetActorLocation(Beats[Cp].Cp + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
			if (AController* C = J->GetController()) C->SetControlRotation(FRotator(0, Beats[Cp].CpYaw, 0));
		}
		J->bInputLocked = false;
	}
	Suspicion = 0.f;
	Wary = 0;
	OutOfSightT = 0.f;
	SinceSeenT = 99.f;
	GraceT = 3.f;
	StartBeat(B);
	if (UNSStory* S = UNSStory::Get(this))
	{
		S->Toast(FailWhy == TEXT("YOU LOST HIM") ? TEXT("Lost him. Keep him in sight: closer, but not too close.")
			: TEXT("He made you. Hang back, and when he looks round, be somewhere else (or look busy)."), FLinearColor(1.f, .7f, .5f), 6.f);
	}
}

void ANSTailJob::JumpTo(int32 B)
{
	if (!Beats.IsValidIndex(B)) return;
	Beat = B;
	const int32 R = RestartBeat();
	if (ANSSupervisor* T = Tgt.Get(); T && Beats[R].bHasStart) T->PlaceAt(Beats[R].Start, Beats[R].StartYaw);
	Suspicion = 0.f;
	Wary = 0;
	OutOfSightT = 0.f;
	GraceT = 3.f;
	bStakeout = false;
	for (int32 i = 0; i <= B; ++i) if (Beats[i].bStakeout) bStakeout = true;
	// you go to where you'd start this stretch over
	int32 Cp = INDEX_NONE;
	for (int32 i = B; i >= 0; --i) if (Beats[i].bHasCp) { Cp = i; break; }
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)); J && Beats.IsValidIndex(Cp))
	{
		J->StopBlending();
		J->SetActorLocation(Beats[Cp].Cp + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
		if (AController* C = J->GetController()) C->SetControlRotation(FRotator(0, Beats[Cp].CpYaw, 0));
	}
	StartBeat(R);
}

void ANSTailJob::SendBack()
{
	// the set's people threw you out: back to the alley
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	const FVector To = StakeoutCp.IsNearlyZero() ? Checkpoint : StakeoutCp;
	const float Yaw = StakeoutCp.IsNearlyZero() ? CheckpointYaw : StakeoutCpYaw;
	if (J)
	{
		J->LeaveHide();
		J->StopBlending();
		J->UnCrouch();
		J->SetActorLocation(To + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
		if (AController* C = J->GetController()) C->SetControlRotation(FRotator(0, Yaw, 0));
		J->bInputLocked = false;
	}
	for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It) if (It->bGuard) It->CalmDown();
	Suspicion = 0.f;
	if (UNSStory* S = UNSStory::Get(this)) S->Toast(TEXT("Thrown out of the lot. \"Closed set, pal. Beat it.\""), FLinearColor(1.f, .7f, .5f), 6.f);
}

const TCHAR* ANSTailJob::CaughtLine() const
{
	static const TCHAR* Lines[] = { TEXT("HEY! Closed set!"), TEXT("No civilians past the tape!"), TEXT("Who let the janitor in?!") };
	return Lines[FMath::RandRange(0, 2)];
}

void ANSTailJob::OnFlash(const FVector& At, const ANSCharacter* By)
{
	Super::OnFlash(At, By);
	ANSSupervisor* T = Tgt.Get();
	if (!T || Step != ENSMissionStep::GetIn) return;
	const FVector Eye = T->EyePoint();
	const float D = FVector::Dist(Eye, At);
	if (D > 2600.f) return;
	FHitResult H;
	FCollisionQueryParams QP(TEXT("NSTailFlash"), false, T);
	if (By) QP.AddIgnoredActor(By);
	if (GetWorld()->LineTraceSingleByChannel(H, Eye, At, ECC_Visibility, QP)) return;
	Suspicion = FMath::Min(1.f, Suspicion + 0.75f * FMath::Clamp(1.3f - D / 2600.f, 0.4f, 1.f));
	SinceSeenT = 0.f;
	T->Say(TEXT("Hey! Was that a FLASH?"), 2.5f);
	T->Hold(2.f, At);
}

void ANSTailJob::SetStep(ENSMissionStep S)
{
	Step = S;
	UNSStory* St = UNSStory::Get(this);
	if (!St) return;
	switch (S)
	{
	case ENSMissionStep::GetIn:
		St->Toast(FString::Printf(TEXT("Up the ladder. %s comes out of Channel 6 any minute."), *TargetName), FLinearColor(1.f, .85f, .3f), 5.f);
		break;
	case ENSMissionStep::Escape:
		ClearTags(true);
		St->Toast(TEXT("That's the story. Back underground: the manhole in the alley's open now."), FLinearColor(.7f, 1.f, .6f), 7.f);
		NS::Play2D(this, TEXT("S_Sparkle"), 0.6f, 1.1f);
		if (!EscapeChase.IsEmpty()) ANSChase::Start(this, EscapeChase);
		break;
	case ENSMissionStep::Done:
	{
		St->EndTitle = Title + TEXT(": DONE");
		if (TimesMade + TimesCaught == 0) UNSCarry::AddHeat(this, -1);
		St->EndLine = FString::Printf(TEXT("Tomorrow's news, on film.   Made %d   ·   Lost him %d   ·   Thrown out %d   ·   %d:%02d   ·   Heat %d/5"),
			TimesMade, TimesLost, TimesCaught, FMath::FloorToInt(Elapsed) / 60, FMath::FloorToInt(Elapsed) % 60, UNSCarry::HeatOf(this));
		St->EndT = 0.f;
		St->FollowerAccum += 30.f;
		NS::Play2D(this, TEXT("S_Sparkle"), 0.7f, 0.9f);
		break;
	}
	default: break;
	}
}

void ANSTailJob::OnChaseDone(ANSChase* C, bool bSafe)
{
	// at the manhole with the lid up: straight down the ladder
	if (!bSafe || !C || !C->bGotAway || Step != ENSMissionStep::Escape) return;
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	ANSLadder* Best = nullptr;
	float BestD = FLT_MAX;
	for (TActorIterator<ANSLadder> It(GetWorld()); It && J; ++It)
	{
		const FVector H = It->Hole.IsNearlyZero() ? It->Top : It->Hole;
		const float D = FVector::Dist2D(H, J->GetActorLocation());
		if (D < BestD) { BestD = D; Best = *It; }
	}
	if (Best && BestD < 600.f) Best->Climb(J, false);
}

bool ANSTailJob::MapTarget(const FVector& From, FVector& Out) const
{
	switch (Step)
	{
	case ENSMissionStep::Briefing: return Super::MapTarget(From, Out);
	case ENSMissionStep::GetIn:
	{
		if (!bOnStreet)
		{
			// the ladder up
			for (TActorIterator<ANSLadder> It(GetWorld()); It; ++It) if (!It->bNoBottom) { Out = It->FootPoint(); return true; }
			return false;
		}
		if (bStakeout) { Out = FVector(7300.f, 2850.f, 0.f); return true; }       // the end of the alley: shoot from there
		if (Tgt.IsValid()) { Out = Tgt->GetActorLocation(); return true; }
		return false;
	}
	case ENSMissionStep::Escape:
		for (TActorIterator<ANSLadder> It(GetWorld()); It; ++It) if (It->bLockedUntilEscape) { Out = It->Hole.IsNearlyZero() ? It->Top : It->Hole; return true; }
		return false;
	default: return false;
	}
}

FString ANSTailJob::Objective() const
{
	switch (Step)
	{
	case ENSMissionStep::Briefing: return TEXT("Talk to the eyes in the drain grate (E)");
	case ENSMissionStep::GetIn:
		if (!bOnStreet) return TEXT("Climb the ladder up to Main Street");
		if (bStakeout) return TEXT("Get the evidence on film. Hold RMB to look through the lens (no flash)");
		if (Beat == 0 && (Stage == EBeatStage::Waiting || Stage == EBeatStage::Facing)) return FString::Printf(TEXT("Find %s outside Channel 6 (across the street)"), *TargetName);
		return FString::Printf(TEXT("Tail %s. Hang back; when he looks round, blend in"), *TargetName);
	case ENSMissionStep::Escape: return TEXT("Back underground: the manhole in the alley");
	default: return TEXT("The Underground has tomorrow's news.");
	}
}

void ANSTailJob::UpdateHud(ANSCharacter* J)
{
	UNSStory* S = UNSStory::Get(this);
	if (!S) return;
	S->TailText.Reset();
	S->WatchText.Reset();
	S->CaseFile.Reset();
	ANSSupervisor* T = Tgt.Get();
	const bool bTailing = J && T && Step == ENSMissionStep::GetIn && bOnStreet && FailT < 0.f && !(Beat == 0 && Stage == EBeatStage::Waiting);
	if (bTailing)
	{
		const float D = FVector::Dist2D(J->GetActorLocation(), T->GetActorLocation());
		const int32 M = FMath::RoundToInt(D / 100.f);
		if (bStakeout) { S->TailText = FString::Printf(TEXT("STAKEOUT  ·  %d m"), M); S->TailColor = FLinearColor(.75f, .8f, 1.f); }
		else if (D < Close) { S->TailText = FString::Printf(TEXT("TOO CLOSE  ·  %d m"), M); S->TailColor = FLinearColor(1.f, .6f, .2f); }
		else if (D > LoseDist * 0.7f || OutOfSightT > LoseSecs * 0.45f) { S->TailText = FString::Printf(TEXT("LOSING HIM  ·  %d m"), M); S->TailColor = FLinearColor(1.f, .3f, .3f); }
		else { S->TailText = FString::Printf(TEXT("TAILING  ·  %d m"), M); S->TailColor = FLinearColor(.55f, 1.f, .6f); }
		if (IsLookingBack() && D < SightRange * 1.15f) S->WatchText = IsMirror() ? TEXT("HE'S WATCHING THE SHOP WINDOW... THE REFLECTION!") : TEXT("HE'S LOOKING BACK!");
	}
	if (bOnStreet && Step <= ENSMissionStep::Escape && Step >= ENSMissionStep::GetIn)
	{
		// (Dec 31) no checklist of what to look for: your notes, written as you see him do things (the tail's cards,
		// in the order you found them out)
		const UNSQuests* Q = UNSQuests::Get(this);
		TArray<const FNSCard*> Seen;
		if (Q) for (const FNSCard& C : Q->Cards) if (C.Id.StartsWith(TEXT("tail_")) && C.State != ENSCardState::Hidden) Seen.Add(&C);
		Seen.StableSort([](const FNSCard& A, const FNSCard& B) { return A.KnownAt < B.KnownAt; });
		for (const FNSCard* C : Seen) S->CaseFile.Add(TEXT("- ") + C->Text);
		if (S->CaseFile.Num() == 0) S->CaseFile.Add(TEXT("..."));
	}
	if (Step == ENSMissionStep::GetIn) S->Detect = FMath::Max(S->Detect, Suspicion);
}

void ANSTailJob::TickAutoFollow(float Dt, ANSCharacter* J)
{
	ANSSupervisor* T = Tgt.Get();
	if (AutoFollow <= 0.f || !J || !T || J->bInputLocked || FailT >= 0.f || IsCaughtNow() || !bOnStreet) return;
	if (J->IsBlending()) J->StopBlending();
	// where to be: in the stakeout, at the end of the alley; otherwise AutoFollow behind him
	FVector Goal = T->GetActorLocation();
	float Keep = AutoFollow;
	if (bStakeout) { Goal = FVector(7300.f, 2850.f, 0.f); Keep = 40.f; }
	Goal.Z = J->GetActorLocation().Z - 90.f;
	const float D = FVector::Dist2D(J->GetActorLocation(), Goal);
	// look at him (so the screenshots see what you'd see)
	if (AController* C = J->GetController())
	{
		const FVector Eye = J->GetActorLocation() + FVector(0, 0, 66.f);
		const FVector At = T->GetActorLocation() + FVector(0, 0, T->HeadTop() * 0.75f);
		C->SetControlRotation(FMath::RInterpTo(C->GetControlRotation(), (At - Eye).Rotation(), Dt, 4.f));
	}
	if (IsLookingBack() || D < Keep) return;          // freeze while he looks round
	AutoPathT -= Dt;
	if (AutoPathT <= 0.f || AutoPath.Num() == 0)
	{
		AutoPathT = 0.5f;
		AutoPath.Reset();
		if (UNavigationPath* P = UNavigationSystemV1::FindPathToLocationSynchronously(this, J->GetActorLocation() - FVector(0, 0, 88.f), Goal))
		{
			for (int32 i = 1; i < P->PathPoints.Num(); ++i) AutoPath.Add(P->PathPoints[i]);
		}
		if (AutoPath.Num() == 0) AutoPath.Add(Goal);
	}
	while (AutoPath.Num() > 1 && FVector::Dist2D(AutoPath[0], J->GetActorLocation()) < 60.f) AutoPath.RemoveAt(0);
	const FVector Dir = (AutoPath[0] - J->GetActorLocation()).GetSafeNormal2D();
	J->AddMovementInput(Dir, FMath::Clamp((D - Keep) / 400.f, 0.25f, 0.6f));
}

void ANSTailJob::Tick(float Dt)
{
	Super::Tick(Dt);
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	UNSStory* S = UNSStory::Get(this);
	bOnStreet = J && J->GetActorLocation().Z > -250.f;
	if (!Tgt.IsValid()) Tgt = Person(Target);

	if (FailT < 0.f) TickBeat(Dt);
	if (Step == ENSMissionStep::GetIn && HasEvidence()) SetStep(ENSMissionStep::Escape);

	const bool bTailing = J && Tgt.IsValid() && Step == ENSMissionStep::GetIn && bOnStreet && FailT < 0.f && !IsCaughtNow()
		&& !(Beat == 0 && (Stage == EBeatStage::Waiting || Stage == EBeatStage::Facing));
	if (bTailing)
	{
		TickWatch(Dt, J);
		// keeping him in sight
		GraceT = FMath::Max(0.f, GraceT - Dt);
		if (!bStakeout && FailT < 0.f && GraceT <= 0.f)
		{
			ANSSupervisor* T = Tgt.Get();
			const FVector Eye = J->GetActorLocation() + FVector(0, 0, 60.f);
			const FVector Chest = T->GetActorLocation() + FVector(0, 0, T->HeadTop() * 0.6f);
			FHitResult H;
			FCollisionQueryParams QP(TEXT("NSTailKeep"), false, J);
			QP.AddIgnoredActor(T);
			const bool bSee = !GetWorld()->LineTraceSingleByChannel(H, Eye, Chest, ECC_Visibility, QP);
			OutOfSightT = bSee ? 0.f : OutOfSightT + Dt;
			const float D = FVector::Dist2D(J->GetActorLocation(), T->GetActorLocation());
			if (D > LoseDist || (OutOfSightT > LoseSecs && D > 1200.f))
			{
				++TimesLost;
				Fail(TEXT("YOU LOST HIM"));
			}
		}
	}
	else if (!IsCaughtNow()) { Suspicion = FMath::Max(0.f, Suspicion - Dt * 0.2f); OutOfSightT = 0.f; }

	// failing a beat: out, start over, in
	if (FailT >= 0.f)
	{
		const float Was = FailT;
		FailT += Dt;
		if (Was < 0.9f && FailT >= 0.9f) Restart();
		const float Black = FailT < 0.9f ? FMath::Clamp((FailT - 0.35f) / 0.5f, 0.f, 1.f) : FMath::Clamp(1.f - (FailT - 1.4f) / 0.6f, 0.f, 1.f);
		if (S) { S->Blackout = Black; S->BlackoutText = FailWhy; S->bCaughtNow = true; }
		if (FailT > 2.1f) { FailT = -1.f; if (S) { S->Blackout = 0.f; S->bCaughtNow = false; } }
	}
	TickAutoFollow(Dt, J);
	UpdateHud(J);
}
