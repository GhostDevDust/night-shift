#include "NSChase.h"
#include "NSPlant.h"
#include "NSCharacter.h"
#include "NSStealth.h"
#include "NSStory.h"
#include "NSInteract.h"
#include "NSAssets.h"
#include "NightShift.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Components/AudioComponent.h"
#include "Components/LightComponent.h"
#include "Components/SpotLightComponent.h"
#include "GameFramework/CharacterMovementComponent.h"

ANSChase::ANSChase()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ANSChase::BeginPlay()
{
	Super::BeginPlay();
	SetAlarm(false);
}

ANSChase* ANSChase::Find(const UObject* Ctx, const FString& InId)
{
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	if (!W) return nullptr;
	for (TActorIterator<ANSChase> It(W); It; ++It) if (It->Id.Equals(InId, ESearchCase::IgnoreCase)) return *It;
	return nullptr;
}

bool ANSChase::Start(const UObject* Ctx, const FString& InId)
{
	ANSChase* C = Find(Ctx, InId);
	if (!C || C->IsRunning() || C->IsDone()) return false;
	C->Begin();
	return true;
}

ANSChase* ANSChase::Running(const UObject* Ctx)
{
	UWorld* W = Ctx ? Ctx->GetWorld() : nullptr;
	if (!W) return nullptr;
	for (TActorIterator<ANSChase> It(W); It; ++It) if (It->IsRunning()) return *It;
	return nullptr;
}

void ANSChase::Gather()
{
	Runners.Reset();
	for (const FString& Name : Chasers)
	{
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
		{
			if (!It->DisplayName.Equals(Name, ESearchCase::IgnoreCase) && !It->Body.Equals(Name, ESearchCase::IgnoreCase)) continue;
			if (Runners.ContainsByPredicate([&](const FRunner& R) { return R.P == *It; })) continue;
			FRunner R;
			R.P = *It;
			R.Home = It->GetActorLocation();
			R.HomeYaw = It->GetActorRotation().Yaw;
			R.SweepIdx = Runners.Num();
			Runners.Add(R);
			break;
		}
	}
	if (Runners.Num() == 0) UE_LOG(LogNightShift, Warning, TEXT("chase %s: nobody to chase you (%s)"), *Id, *FString::Join(Chasers, TEXT(", ")));
}

void ANSChase::Begin()
{
	if (IsRunning()) return;
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	// one at a time: whatever else was going on is over (the night count, when the lockdown starts)
	for (TActorIterator<ANSChase> It(GetWorld()); It; ++It) if (*It != this && It->IsRunning()) It->Finish(false, true);
	Gather();
	if (Runners.Num() == 0 || !J) return;
	for (FRunner& R : Runners) { R.P->bChaseOwned = true; R.P->CalmDown(); }
	RetryAt = Retry.IsNearlyZero() ? J->GetActorLocation() - FVector(0, 0, 92.f) : Retry;
	RetryAtYaw = Retry.IsNearlyZero() && J->GetController() ? J->GetController()->GetControlRotation().Yaw : RetryYaw;
	TimesCaught = 0;
	bGotAway = false;
	LastKnown = J->GetActorLocation();
	SinceSeen = 0.f;
	if (UNSStory* S = UNSStory::Get(this)) if (!StartToast.IsEmpty()) S->Toast(StartToast, FLinearColor(1.f, .45f, .35f), 4.f);
	if (!StartWho.IsEmpty())
	{
		for (TActorIterator<ANSSupervisor> It(GetWorld()); It; ++It)
			if (It->DisplayName.Equals(StartWho, ESearchCase::IgnoreCase) || It->Body.Equals(StartWho, ESearchCase::IgnoreCase)) { It->Say(StartLine, 4.f); break; }
	}
	NS::Play2D(this, TEXT("S_Boop"), 0.8f, 0.8f);
	if (bAlarm) SetAlarm(true);
	UE_LOG(LogNightShift, Log, TEXT("chase %s: begins (%d after you)"), *Id, Runners.Num());
	switch (Kind)
	{
	case ENSChaseKind::Chase: Grace = 0.8f; SetState(EState::Chasing); break;
	case ENSChaseKind::Hide: SetState(EState::Countdown); break;
	case ENSChaseKind::Hunt: StartSweeping(); break;
	}
}

void ANSChase::SetState(EState S)
{
	State = S;
	StateT = 0.f;
	if (S == EState::Searching)
	{
		// spread out round where they last saw you and look about
		int32 i = 0;
		for (FRunner& R : Runners)
		{
			if (!R.P.IsValid()) continue;
			R.P->ChaseStop();
			const float A = i * 2.3f + FMath::FRand();
			const FVector At = LastKnown + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * (i == 0 ? 60.f : 220.f);
			R.P->ScriptGo({ FVector(At.X, At.Y, R.P->GetActorLocation().Z) }, RunSpeed * 0.5f);
			R.bWalking = true; R.HoldT = 0.f;
			++i;
		}
		if (Runners.Num() > 0 && Runners[0].P.IsValid())
		{
			static const TCHAR* L[] = { TEXT("Where'd he go?!"), TEXT("He was RIGHT here..."), TEXT("Spread out. Find him."), TEXT("Check behind everything.") };
			Runners[0].P->Say(L[FMath::RandRange(0, 3)], 2.5f);
		}
	}
}

void ANSChase::StartSweeping()
{
	for (FRunner& R : Runners)
	{
		if (!R.P.IsValid()) continue;
		R.P->ChaseStop();
		R.P->ScriptStop();
		R.bWalking = false;
		R.HoldT = 0.f;
	}
	SetState(EState::Sweep);
}

void ANSChase::SayFrom(ANSSupervisor* P, const FString& Lines, float Secs)
{
	if (!P || Lines.IsEmpty()) return;
	TArray<FString> L;
	Lines.ParseIntoArray(L, TEXT("|"));
	if (L.Num() > 0) P->Say(L[FMath::RandRange(0, L.Num() - 1)], Secs);
}

bool ANSChase::Sees(const ANSSupervisor* G, const ANSCharacter* J, bool bCone) const
{
	if (!G || !J || G->IsGrabbed()) return false;
	if (bLockersHide && J->IsHiddenFromGuards()) return false;
	const FVector Eye = G->EyePoint();
	const FVector Tgt = J->GetActorLocation() + FVector(0, 0, J->bIsCrouched ? 10.f : 45.f);
	const FVector To = Tgt - Eye;
	const float D = To.Size();
	float Range = bCone ? SweepSight : SightRange;
	if (bCone && J->bIsCrouched) Range *= 0.6f;
	if (D > Range) return false;
	if (bCone && FVector::Dist2D(Tgt, Eye) > 200.f)
	{
		const float Cos = FVector::DotProduct(G->GazeDir(), To.GetSafeNormal2D());
		if (Cos < FMath::Cos(FMath::DegreesToRadians(G->SightAngle + 6.f))) return false;
	}
	FHitResult H;
	FCollisionQueryParams Q(TEXT("NSChaseLOS"), false, G);
	Q.AddIgnoredActor(J);
	for (const FRunner& R : Runners) if (R.P.IsValid()) Q.AddIgnoredActor(R.P.Get());
	return !GetWorld()->LineTraceSingleByChannel(H, Eye, Tgt, ECC_Visibility, Q);
}

void ANSChase::Caught(ANSSupervisor* By)
{
	State = EState::Caught;
	StateT = 0.f;
	CaughtT = 0.f;
	++TimesCaught;
	if (ANSMission* M = ANSMission::Get(this)) ++M->TimesCaught;      // (it counts on the job's end card)
	static const TCHAR* L[] = { TEXT("GOTCHA!"), TEXT("Got you now, custodian."), TEXT("Nowhere to run, janitor."), TEXT("Hand over the camera.") };
	if (By) By->Say(L[FMath::RandRange(0, 3)], 3.f);
	NS::Play2D(this, TEXT("S_Boop"), 0.8f, 0.6f);
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0))) J->bInputLocked = true;
	for (FRunner& R : Runners) if (R.P.IsValid()) { R.P->ChaseStop(); R.P->ScriptStop(); }
}

void ANSChase::Reset()
{
	// the darkest moment of the fade: you're back where it began, so are they
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (J)
	{
		J->LeaveHide();
		J->UnCrouch();
		J->SetActorLocation(RetryAt + FVector(0, 0, 92.f), false, nullptr, ETeleportType::TeleportPhysics);
		J->GetCharacterMovement()->StopMovementImmediately();
		if (AController* C = J->GetController()) C->SetControlRotation(FRotator(0, RetryAtYaw, 0));
		J->Stamina = 1.f;
		J->bWinded = false;
	}
	for (FRunner& R : Runners)
	{
		if (!R.P.IsValid()) continue;
		R.P->PlaceAt(R.Home, R.HomeYaw);
		R.SweepIdx = &R - Runners.GetData();
		R.Swept = 0;
		R.bWalking = false;
	}
	LastKnown = J ? J->GetActorLocation() : FVector::ZeroVector;
	SinceSeen = 0.f;
}

void ANSChase::Finish(bool bSafe, bool bQuiet)
{
	if (State == EState::Done) return;
	State = EState::Done;
	bGotAway = bSafe;
	SetAlarm(false);
	for (FRunner& R : Runners)
	{
		if (!R.P.IsValid()) continue;
		R.P->ChaseStop();
		R.P->bChaseOwned = false;
		R.P->CalmDown();
		// back to what they were doing (a waypoint loop, following their boss) from where they started
		R.P->ScriptGo({ R.Home }, FMath::Max(150.f, R.P->WalkSpeed * 1.3f));
	}
	if (UNSStory* S = UNSStory::Get(this))
	{
		S->ChaseText.Reset();
		S->ChaseObjective.Reset();
		S->ChaseHeat = 0.f;
		if (!bSafe && !bQuiet && !DoneToast.IsEmpty()) S->Toast(DoneToast, FLinearColor(.7f, 1.f, .7f), 5.f);
		if (bOwnBlack) { S->Blackout = 0.f; bOwnBlack = false; }
	}
	if (ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0))) J->bInputLocked = false;
	UE_LOG(LogNightShift, Log, TEXT("chase %s: over (%s, caught %d)"), *Id, bSafe ? TEXT("got away") : TEXT("lost them"), TimesCaught);
	if (ANSMission* M = ANSMission::Get(this); M && !bQuiet) M->OnChaseDone(this, bSafe);
}

void ANSChase::SetAlarm(bool bOn)
{
	if (bOn && !AlarmSound)
	{
		if (USoundBase* Snd = NS::Sound(TEXT("S_Alarm"))) AlarmSound = UGameplayStatics::SpawnSound2D(this, Snd, 0.3f, 1.f, 0.f, nullptr, false, false);
	}
	if (!bOn && AlarmSound) { AlarmSound->FadeOut(1.5f, 0.f); AlarmSound = nullptr; }
	if (AlarmLights.Num() == 0 && !AlarmLightTag.IsNone())
	{
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (!It->ActorHasTag(AlarmLightTag)) continue;
			TArray<ULightComponent*> L;
			It->GetComponents<ULightComponent>(L);
			for (ULightComponent* C : L) AlarmLights.Add(C);
		}
	}
	for (const TWeakObjectPtr<ULightComponent>& L : AlarmLights) if (L.IsValid()) L->SetVisibility(bOn);
	// a lockdown locks the doors tagged for it (the STAFF ONLY door)
	if (bAlarm) for (TActorIterator<ANSDoor> It(GetWorld()); It; ++It) if (It->ActorHasTag(TEXT("Lockdown"))) It->bLocked = bOn;
}

FString ANSChase::ObjectiveText() const
{
	switch (State)
	{
	case EState::Countdown: return TEXT("Someone's coming! HIDE (a locker, a duct)");
	case EState::Sweep: return Kind == ENSChaseKind::Hide ? TEXT("Stay hidden until they're gone") : Objective;
	case EState::Searching: return TEXT("They lost you. Stay out of sight");
	case EState::Busted: return TEXT("They saw you get in there...");
	default: return Objective;
	}
}

bool ANSChase::MapTarget(const FVector& From, FVector& Out) const
{
	if (!IsRunning() || State == EState::Caught) return false;
	const ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	const bool bTucked = J && J->IsHiddenFromGuards();
	TArray<FVector> Cands = SafePoints;
	const bool bWantHide = bLockersHide && !bTucked && (Kind != ENSChaseKind::Hunt || State == EState::Chasing);
	if (bWantHide)
	{
		for (TActorIterator<ANSHideCloset> It(GetWorld()); It; ++It) if (!It->IsOccupied()) Cands.Add(It->OutsidePoint());
	}
	if (bTucked && Kind != ENSChaseKind::Hunt) return false;     // (you're where you need to be)
	float Best = FLT_MAX;
	for (const FVector& C : Cands)
	{
		const float Mine = FVector::Dist2D(From, C);
		float Score = Mine;
		// somewhere they'll get to first is no good
		for (const FRunner& R : Runners) if (R.P.IsValid() && FVector::Dist2D(R.P->GetActorLocation(), C) < Mine * 0.8f) Score += 2500.f;
		if (Score < Best) { Best = Score; Out = C; }
	}
	return Best < FLT_MAX;
}

FString ANSChase::Describe() const
{
	static const TCHAR* Names[] = { TEXT("Idle"), TEXT("Countdown"), TEXT("Sweep"), TEXT("Chasing"), TEXT("Searching"), TEXT("Busted"), TEXT("Caught"), TEXT("Done") };
	FString Out = FString::Printf(TEXT("chase %s: %s %.1fs heat %.2f caught %d seen %.1fs ago"), *Id, Names[(int32)State], StateT, Heat, TimesCaught, SinceSeen);
	const APawn* J = UGameplayStatics::GetPlayerPawn(this, 0);
	for (const FRunner& R : Runners)
	{
		if (!R.P.IsValid()) continue;
		Out += FString::Printf(TEXT(" | %s %.0f m%s"), *R.P->DisplayName, J ? FVector::Dist2D(J->GetActorLocation(), R.P->GetActorLocation()) / 100.f : 0.f, R.P->IsChasing() ? TEXT(" running") : TEXT(""));
	}
	return Out;
}

void ANSChase::TickRunners(float Dt, ANSCharacter* J)
{
	const bool bTucked = J->IsHiddenFromGuards();
	switch (State)
	{
	case EState::Chasing:
	{
		if (Grace > 0.f)
		{
			// a beat to react: they turn your way
			Grace -= Dt;
			for (FRunner& R : Runners) if (R.P.IsValid()) R.P->Hold(0.2f, J->GetActorLocation());
			break;
		}
		int32 i = 0;
		for (FRunner& R : Runners)
		{
			if (!R.P.IsValid()) continue;
			const float A = i++ * 2.1f;
			R.P->ChaseTo(LastKnown + (i > 1 ? FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * 45.f : FVector::ZeroVector), RunSpeed);
			R.SayT -= Dt;
			if (R.SayT <= 0.f && SinceSeen < 0.5f)
			{
				R.SayT = FMath::FRandRange(4.f, 7.f);
				static const TCHAR* L[] = { TEXT("STOP RIGHT THERE!"), TEXT("Get back here, custodian!"), TEXT("He's got a CAMERA!"), TEXT("Grab him!"), TEXT("You can't hide, janitor!") };
				if (!ShoutLines.IsEmpty()) SayFrom(R.P.Get(), ShoutLines, 2.2f);
				else R.P->Say(L[FMath::RandRange(0, 4)], 2.2f);
			}
			// close enough to grab
			const FVector D = J->GetActorLocation() - R.P->GetActorLocation();
			if (!bTucked && D.Size2D() < CatchDist && FMath::Abs(D.Z - 92.f) < 160.f) { Caught(R.P.Get()); return; }
		}
		float Nearest = FLT_MAX;
		for (const FRunner& R : Runners) if (R.P.IsValid()) Nearest = FMath::Min(Nearest, FVector::Dist2D(R.P->GetActorLocation(), J->GetActorLocation()));
		// out of sight long enough, and far enough off: you've outrun them
		if (SinceSeen > LoseSecs && Nearest > 1200.f) SetState(EState::Searching);
		// they got to where they saw you last and you're not there
		else if (SinceSeen > 1.5f)
		{
			bool bAllThere = true;
			for (const FRunner& R : Runners) if (R.P.IsValid() && FVector::Dist2D(R.P->GetActorLocation(), LastKnown) > 150.f) bAllThere = false;
			if (bAllThere) SetState(EState::Searching);
		}
		break;
	}
	case EState::Searching:
	{
		for (FRunner& R : Runners)
		{
			if (!R.P.IsValid()) continue;
			if (R.bWalking && R.P->ScriptDone()) { R.bWalking = false; R.HoldT = 0.f; }
			if (!R.bWalking && !R.P->IsHolding())
			{
				// look one way, then another
				R.P->Hold(FMath::FRandRange(1.2f, 2.2f), R.P->GetActorLocation() + FRotator(0, FMath::FRandRange(-180.f, 180.f), 0).Vector() * 300.f);
			}
		}
		if (StateT > SearchSecs + 2.5f)
		{
			if (Kind == ENSChaseKind::Chase)
			{
				if (Runners.Num() > 0 && Runners[0].P.IsValid())
				{
					static const TCHAR* L[] = { TEXT("...lost him."), TEXT("Gone. Blast it."), TEXT("He'll turn up. They always do.") };
					Runners[0].P->Say(L[FMath::RandRange(0, 2)], 3.f);
				}
				Finish(false);
			}
			else StartSweeping();
		}
		break;
	}
	case EState::Busted:
	{
		ANSSupervisor* B = Buster.Get();
		ANSHideCloset* L = BustedLocker.Get();
		if (!B || !L || !J->IsInLocker()) { SetState(EState::Chasing); break; }
		if (B->ScriptDone() && FVector::Dist2D(B->GetActorLocation(), L->OutsidePoint()) > 120.f) B->ScriptGo({ L->OutsidePoint() - FVector(0, 0, 92.f) }, RunSpeed * 0.7f);
		if (FVector::Dist2D(B->GetActorLocation(), L->OutsidePoint()) < 140.f)
		{
			B->Say(TEXT("Saw you get in there. OUT."), 3.f);
			L->Leave(J);
			Caught(B);
		}
		break;
	}
	case EState::Sweep:
	{
		if (Sweep.Num() == 0) break;
		bool bAllDone = true;
		for (FRunner& R : Runners)
		{
			if (!R.P.IsValid()) continue;
			if (Kind == ENSChaseKind::Hide && R.Swept >= Sweep.Num()) continue;      // (on their way out)
			bAllDone = false;
			if (R.bWalking && R.P->ScriptDone())
			{
				R.bWalking = false;
				R.HoldT = SweepLook;
				const FVector P = R.P->GetActorLocation();
				R.P->Hold(SweepLook, P + FRotator(0, R.P->GetActorRotation().Yaw + FMath::FRandRange(-70.f, 70.f), 0).Vector() * 400.f);
				if (FMath::FRand() < 0.4f) SayFrom(R.P.Get(), SweepLines);
				++R.Swept;
				R.SweepIdx = (R.SweepIdx + 1) % Sweep.Num();
				if (Kind == ENSChaseKind::Hide && R.Swept >= Sweep.Num()) R.P->ScriptGo({ R.Home }, SweepSpeed);      // done: off they go
			}
			else if (!R.bWalking && (R.HoldT -= Dt) <= 0.f)
			{
				const FVector P = Sweep[R.SweepIdx % Sweep.Num()];
				R.P->ScriptGo({ FVector(P.X, P.Y, R.P->GetActorLocation().Z) }, SweepSpeed);
				R.bWalking = true;
			}
		}
		if (bAllDone)
		{
			// a hide: they've looked and left (once they're on their way and you're not in their sight)
			bool bHome = true;
			for (const FRunner& R : Runners) if (R.P.IsValid() && FVector::Dist2D(R.P->GetActorLocation(), R.Home) > 300.f) bHome = false;
			if (bHome || StateT > 60.f) Finish(false);
		}
		break;
	}
	default: break;
	}
}

void ANSChase::Tick(float Dt)
{
	Super::Tick(Dt);
	ANSCharacter* J = Cast<ANSCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	UNSStory* S = UNSStory::Get(this);
	ANSMission* M = ANSMission::Get(this);
	if (!J) return;

	// a trigger box: walk in, and it starts (once)
	if (State == EState::Idle && !bTriggered && !TriggerExtent.IsNearlyZero())
	{
		const FVector D = (J->GetActorLocation() - FVector(0, 0, 92.f) - TriggerAt).GetAbs();
		const bool bStep = !M || (int32)M->Step >= TriggerStep;
		if (bStep && D.X < TriggerExtent.X && D.Y < TriggerExtent.Y && D.Z < TriggerExtent.Z && !(Running(this))) { bTriggered = true; Begin(); }
	}
	if (!IsRunning()) return;
	StateT += Dt;
	// the job finished some other way (back to the closet)
	if (M && M->Step == ENSMissionStep::Done) { Finish(true); return; }

	// the alarm lights turn
	if (bAlarm) for (const TWeakObjectPtr<ULightComponent>& L : AlarmLights) if (L.IsValid()) L->GetOwner()->AddActorWorldRotation(FRotator(0, 240.f * Dt, 0));

	// caught: out, back to the start, in
	if (State == EState::Caught)
	{
		const float Was = CaughtT;
		CaughtT += Dt;
		if (Was < 0.9f && CaughtT >= 0.9f) Reset();
		const float Black = CaughtT < 0.9f ? FMath::Clamp((CaughtT - 0.35f) / 0.5f, 0.f, 1.f) : FMath::Clamp(1.f - (CaughtT - 1.3f) / 0.6f, 0.f, 1.f);
		if (S) { S->Blackout = Black; S->BlackoutText = CaughtText; bOwnBlack = true; S->ChaseText = TEXT("CAUGHT"); }
		if (CaughtT > 2.f)
		{
			CaughtT = -1.f;
			J->bInputLocked = false;
			if (S) { S->Blackout = 0.f; bOwnBlack = false; S->Toast(TEXT("Again. RUN!"), FLinearColor(1.f, .5f, .4f), 2.5f); }
			if (Kind == ENSChaseKind::Chase) { Grace = 1.2f; SetState(EState::Chasing); }
			else if (Kind == ENSChaseKind::Hide) SetState(EState::Countdown);
			else StartSweeping();
		}
		return;
	}

	// what they can see of you
	const bool bTucked = bLockersHide && J->IsHiddenFromGuards();
	bool bSeen = false;
	if (State != EState::Countdown)
	{
		const bool bCone = State == EState::Sweep || State == EState::Searching;
		for (const FRunner& R : Runners)
		{
			if (!R.P.IsValid()) continue;
			if (Sees(R.P.Get(), J, bCone)) { bSeen = true; break; }
			// running right by them is loud
			if (bCone && J->IsNoisy() && FVector::Dist2D(R.P->GetActorLocation(), J->GetActorLocation()) < 600.f) { bSeen = true; break; }
		}
	}
	if (bSeen) { SinceSeen = 0.f; LastKnown = J->GetActorLocation(); }
	else SinceSeen += Dt;

	// just got into a locker or a duct: did they see you do it?
	if (bTucked && !bPrevHidden && (State == EState::Chasing || State == EState::Searching))
	{
		ANSSupervisor* Closest = nullptr;
		float Best = FLT_MAX;
		for (const FRunner& R : Runners) if (R.P.IsValid()) { const float D = FVector::Dist2D(R.P->GetActorLocation(), J->GetActorLocation()); if (D < Best) { Best = D; Closest = R.P.Get(); } }
		if (SinceSeen < 0.9f && Best < 1100.f && Closest && J->IsInLocker())
		{
			for (TActorIterator<ANSHideCloset> It(GetWorld()); It; ++It) if (It->IsOccupied()) BustedLocker = *It;
			Buster = Closest;
			for (const FRunner& R : Runners) if (R.P.IsValid()) R.P->ChaseStop();
			if (BustedLocker.IsValid()) Closest->ScriptGo({ BustedLocker->OutsidePoint() - FVector(0, 0, 92.f) }, RunSpeed * 0.7f);
			SetState(EState::Busted);
		}
		else if (SinceSeen < 0.9f && Closest)
		{
			Closest->Say(TEXT("He's in the VENTS! ...I'm not fitting in there."), 3.f);
			SetState(EState::Searching);
		}
		else if (State == EState::Chasing) SetState(EState::Searching);
	}
	bPrevHidden = bTucked;

	// seen while they're looking (or after they'd lost you): after you
	if (bSeen && (State == EState::Sweep || State == EState::Searching))
	{
		for (FRunner& R : Runners)
		{
			if (!R.P.IsValid() || !Sees(R.P.Get(), J, true)) continue;
			static const TCHAR* L[] = { TEXT("THERE! Get him!"), TEXT("Hey! YOU!"), TEXT("There he is!") };
			R.P->Say(L[FMath::RandRange(0, 2)], 2.5f);
			break;
		}
		NS::Play2D(this, TEXT("S_Boop"), 0.7f, 1.2f);
		Grace = 0.35f;
		SetState(EState::Chasing);
	}
	if (State == EState::Countdown && StateT >= Countdown) StartSweeping();

	// a safe point: get there (and hold on a moment: a lid to lift) and you're away
	bool bAtSafe = false;
	for (const FVector& P : SafePoints)
	{
		const FVector D = J->GetActorLocation() - FVector(0, 0, 92.f) - P;
		if (D.Size2D() < SafeRadius && FMath::Abs(D.Z) < 250.f) bAtSafe = true;
	}
	SafeT = bAtSafe ? SafeT + Dt : 0.f;
	if (bAtSafe && SafeT >= SafeHold) { Finish(true); return; }

	TickRunners(Dt, J);
	if (!IsRunning()) return;

	// the HUD: what's happening, how close they are
	float Nearest = FLT_MAX;
	for (const FRunner& R : Runners) if (R.P.IsValid()) Nearest = FMath::Min(Nearest, FVector::Dist2D(R.P->GetActorLocation(), J->GetActorLocation()));
	Heat = State == EState::Countdown ? 0.f : FMath::Clamp(1.f - (Nearest - CatchDist) / 1600.f, 0.f, 1.f) * (State == EState::Chasing || State == EState::Busted ? 1.f : 0.55f);
	for (FRunner& R : Runners) if (R.P.IsValid() && R.P->bGuard) R.P->Suspicion = Heat;      // (a job's eye meter reads them)
	if (S)
	{
		S->ChaseHeat = Heat;
		S->ChaseObjective = ObjectiveText();
		switch (State)
		{
		case EState::Countdown: S->ChaseText = FString::Printf(TEXT("HIDE!   %d"), FMath::CeilToInt(FMath::Max(0.f, Countdown - StateT))); S->ChaseColor = FLinearColor(1.f, .8f, .2f); break;
		case EState::Chasing: S->ChaseText = bTucked ? TEXT("HOLD YOUR BREATH...") : SinceSeen < 1.f ? TEXT("RUN!") : TEXT("THEY'RE COMING"); S->ChaseColor = FLinearColor(1.f, .3f, .25f); break;
		case EState::Searching: S->ChaseText = TEXT("SEARCHING FOR YOU..."); S->ChaseColor = FLinearColor(1.f, .65f, .3f); break;
		case EState::Busted: S->ChaseText = TEXT("THEY SAW YOU GET IN!"); S->ChaseColor = FLinearColor(1.f, .3f, .25f); break;
		case EState::Sweep: S->ChaseText = Kind == ENSChaseKind::Hunt ? TEXT("LOCKDOWN") : TEXT("THEY'RE HERE. DON'T MOVE."); S->ChaseColor = FLinearColor(1.f, .45f, .3f); break;
		default: S->ChaseText.Reset(); break;
		}
		if (bAtSafe && SafeHold > 0.f) { S->ChaseText = FString::Printf(TEXT("%s %d%%"), *SafeLabel, FMath::RoundToInt(100.f * SafeT / SafeHold)); S->ChaseColor = FLinearColor(.6f, 1.f, .6f); }
	}
}
