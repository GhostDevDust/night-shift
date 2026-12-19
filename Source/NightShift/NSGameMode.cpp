#include "NSGameMode.h"
#include "NSCharacter.h"
#include "NSPlayerController.h"

ANSGameMode::ANSGameMode()
{
	DefaultPawnClass = ANSCharacter::StaticClass();
	PlayerControllerClass = ANSPlayerController::StaticClass();
}
