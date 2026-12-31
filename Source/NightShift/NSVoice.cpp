#include "NSVoice.h"
#include "NSAssets.h"
#include "NightShift.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/Package.h"

namespace
{
	struct FVoiceConfig
	{
		TMap<FString, FString> Names, Bodies;
		TArray<TPair<FString, FString>> Prefixes;
		FString Default = TEXT("am_eric");
	};

	const FVoiceConfig& Config()
	{
		static FVoiceConfig C;
		static bool bLoaded = false;
		if (bLoaded) return C;
		bLoaded = true;
		FString Text;
		TSharedPtr<FJsonObject> Root;
		if (!FFileHelper::LoadFileToString(Text, *(FPaths::ProjectDir() / TEXT("Data/voices.json")))
			|| !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
		{
			UE_LOG(LogNightShift, Warning, TEXT("voices: can't read Data/voices.json"));
			return C;
		}
		auto Map = [&](const TCHAR* Key, TFunctionRef<void(const FString&, const FString&)> Each) {
			const TSharedPtr<FJsonObject>* O = nullptr;
			if (Root->TryGetObjectField(Key, O) && O)
				for (const auto& KV : (*O)->Values) { FString V; if (KV.Value->TryGetString(V)) Each(FString(KV.Key), V); }
		};
		Map(TEXT("names"), [&](const FString& K, const FString& V) { C.Names.Add(K, V); });
		Map(TEXT("bodies"), [&](const FString& K, const FString& V) { C.Bodies.Add(K, V); });
		Map(TEXT("prefixes"), [&](const FString& K, const FString& V) { C.Prefixes.Add({ K, V }); });
		Root->TryGetStringField(TEXT("default"), C.Default);
		return C;
	}

	/** A clip, read once: 16-bit mono PCM. */
	struct FClip
	{
		TArray<uint8> Pcm;
		int32 Rate = 24000;
		float Secs = 0.f;
	};

	TSharedPtr<FClip> Load(const FString& Voice, const FString& Line)
	{
		static TMap<FString, TSharedPtr<FClip>> Cache;
		const FString Path = FPaths::ProjectDir() / TEXT("Data/voices") / Voice / FString::Printf(TEXT("%08x.wav"), NSVoice::Hash(Voice, Line));
		if (TSharedPtr<FClip>* Have = Cache.Find(Path)) return *Have;
		TSharedPtr<FClip> Clip;
		TArray<uint8> Bytes;
		if (FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent) && Bytes.Num() > 44 && FMemory::Memcmp(Bytes.GetData(), "RIFF", 4) == 0)
		{
			// walk the chunks: fmt (16-bit mono expected), then data
			int32 Rate = 24000, Channels = 1, Bits = 16, Pos = 12;
			while (Pos + 8 <= Bytes.Num())
			{
				const int32 Size = *(const int32*)(Bytes.GetData() + Pos + 4);
				if (FMemory::Memcmp(Bytes.GetData() + Pos, "fmt ", 4) == 0 && Pos + 24 <= Bytes.Num())
				{
					Channels = *(const uint16*)(Bytes.GetData() + Pos + 10);
					Rate = *(const int32*)(Bytes.GetData() + Pos + 12);
					Bits = *(const uint16*)(Bytes.GetData() + Pos + 22);
				}
				else if (FMemory::Memcmp(Bytes.GetData() + Pos, "data", 4) == 0 && Channels == 1 && Bits == 16)
				{
					const int32 N = FMath::Min(Size, Bytes.Num() - Pos - 8);
					Clip = MakeShared<FClip>();
					Clip->Pcm.Append(Bytes.GetData() + Pos + 8, N);
					Clip->Rate = Rate;
					Clip->Secs = N / 2.f / FMath::Max(1, Rate);
					break;
				}
				Pos += 8 + Size + (Size & 1);
			}
		}
		if (!Clip.IsValid())
		{
			// not made yet: note it for Tools/voices.mjs (once per run)
			static TSet<FString> Noted;
			const FString Key = Voice + TEXT("|") + Line.TrimStartAndEnd();
			if (!Noted.Contains(Key))
			{
				Noted.Add(Key);
				FFileHelper::SaveStringToFile(Key + LINE_TERMINATOR, *(FPaths::ProjectSavedDir() / TEXT("voice-missing.txt")),
					FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
			}
		}
		Cache.Add(Path, Clip);
		return Clip;
	}
}

FString NSVoice::VoiceFor(const FString& Name, const FString& Body)
{
	const FVoiceConfig& C = Config();
	FString N = Name;
	int32 Paren;
	if (N.FindChar(TEXT('('), Paren)) N = N.Left(Paren);
	N.TrimStartAndEndInline();
	if (const FString* V = C.Names.Find(N)) return *V;
	for (const TPair<FString, FString>& P : C.Prefixes) if (N.StartsWith(P.Key, ESearchCase::CaseSensitive)) return P.Value;
	if (const FString* V = C.Bodies.Find(Body)) return *V;
	return C.Default;
}

uint32 NSVoice::Hash(const FString& Voice, const FString& Line)
{
	const FString S = Voice + TEXT("|") + Line.TrimStartAndEnd();
	uint32 H = 0x811c9dc5u;
	for (const TCHAR Ch : S) { H ^= (uint16)Ch; H *= 16777619u; }
	return H;
}

float NSVoice::Length(const FString& Voice, const FString& Line)
{
	const TSharedPtr<FClip> C = Load(Voice, Line);
	return C.IsValid() ? C->Secs : -1.f;
}

float NSVoice::Hold(const FString& Voice, const FString& Line, float ReadSecs)
{
	const float L = Length(Voice, Line);
	return L > 0.f ? L + 0.45f : ReadSecs;
}

float NSVoice::Speak(const UObject* Ctx, const FString& Voice, const FString& Line, USceneComponent* At, float Volume, float Range, UAudioComponent** OutComp)
{
	if (OutComp) *OutComp = nullptr;
	const TSharedPtr<FClip> C = Load(Voice, Line);
	if (!C.IsValid() || !Ctx) return -1.f;
	// a fresh procedural wave each time (it plays what's queued, once)
	USoundWaveProcedural* W = NewObject<USoundWaveProcedural>(GetTransientPackage());
	W->SetSampleRate(C->Rate);
	W->NumChannels = 1;
	W->Duration = C->Secs;
	W->SoundGroup = SOUNDGROUP_Voice;
	W->bLooping = false;
	W->QueueAudio(C->Pcm.GetData(), C->Pcm.Num());
	UAudioComponent* A = At
		? UGameplayStatics::SpawnSoundAttached(W, At, NAME_None, FVector::ZeroVector, EAttachLocation::KeepRelativeOffset, true, Volume, 1.f, 0.f, NS::Attenuation(Range))
		: UGameplayStatics::SpawnSound2D(Ctx, W, Volume);
	if (OutComp) *OutComp = A;
	return C->Secs;
}
