#pragma once
#include "CoreMinimal.h"

class USceneComponent;
class UAudioComponent;

/** Everyone's voices (Dec 31): every line spoken out loud instead of written over heads.
 *  The clips are made ahead of time by Tools/voices.mjs (Kokoro, on this PC) into Data/voices/<voice>/<hash>.wav and
 *  loaded here when first said (no import step: regenerate them any time). Who sounds like whom: Data/voices.json.
 *  A line with no clip yet is still subtitled, and logged to Saved/voice-missing.txt for the next Tools/voices.mjs. */
namespace NSVoice
{
	/** A speaker's voice: their display name, else a name prefix, else their blueprint, else the default. */
	FString VoiceFor(const FString& Name, const FString& Body = FString());
	/** The clip's file name (FNV-1a over "voice|line": Tools/voices.mjs computes the same). */
	uint32 Hash(const FString& Voice, const FString& Line);
	/** How long this line is in this voice, in seconds (-1: no clip). */
	float Length(const FString& Voice, const FString& Line);
	/** Say it: from At (3D, following it, heard out to Range cm), or with no At in your ear (2D).
	 *  Returns the clip's length in seconds, or -1 if there's no clip (then nothing plays). */
	float Speak(const UObject* Ctx, const FString& Voice, const FString& Line, USceneComponent* At = nullptr, float Volume = 1.f,
		float Range = 2200.f, UAudioComponent** OutComp = nullptr);
	/** How long to hold a line on screen: its clip plus a breath, or a reading time when there's no clip. */
	float Hold(const FString& Voice, const FString& Line, float ReadSecs);
}
