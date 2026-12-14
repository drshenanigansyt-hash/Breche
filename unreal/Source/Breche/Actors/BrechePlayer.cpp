#include "Actors/BrechePlayer.h"
#include "Map/BrecheWall.h"
#include "Actors/BrecheDoor.h"
#include "Core/BrecheAssets.h"
#include "Core/BrecheGameMode.h"
#include "Core/BrecheSettings.h"
#include "Core/BrecheMouseLook.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "CollisionShape.h"

ABrechePlayer::ABrechePlayer()
{
	bIsPlayer = true;
	bUseControllerRotationYaw = true;
	bUseControllerRotationPitch = false;

	Camera = CreateDefaultSubobject<UCameraComponent>("Camera");
	Camera->SetupAttachment(GetCapsuleComponent());
	Camera->SetRelativeLocation(FVector(0, 0, StandEye - 90.f));
	Camera->bUsePawnControlRotation = false;

	// fp_arms.glb on the camera; only the player sees them, and they never shadow the world.
	Arms = CreateDefaultSubobject<USkeletalMeshComponent>("Arms");
	Arms->SetupAttachment(Camera);
	Arms->SetOnlyOwnerSee(true);
	Arms->CastShadow = false;
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ArmsGun = CreateDefaultSubobject<UStaticMeshComponent>("ArmsGun");
	ArmsGun->SetupAttachment(Arms, "weapon");
	ArmsGun->SetRelativeRotation(BrecheGunToBone);
	ArmsGun->SetOnlyOwnerSee(true);
	ArmsGun->CastShadow = false;
	ArmsGun->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// The third-person body still casts the player's shadow.
	GetMesh()->SetOwnerNoSee(true);
	GetMesh()->bCastHiddenShadow = true;
	GunMesh->SetOwnerNoSee(true);
	GunMesh->bCastHiddenShadow = true;
}

void ABrechePlayer::BeginPlay()
{
	Super::BeginPlay();
	const UBrecheSettings* S = UBrecheSettings::Get();
	if (USkeletalMesh* M = S->ArmsMesh.LoadSynchronous())
	{
		Arms->SetSkeletalMesh(M);
	}
	if (TSubclassOf<UAnimInstance> A = S->ArmsAnimClass.LoadSynchronous())
	{
		Arms->SetAnimInstanceClass(A);
	}
	if (USkeletalMesh* M = S->OperatorMesh.LoadSynchronous())
	{
		GetMesh()->SetSkeletalMesh(M);
	}
	if (TSubclassOf<UAnimInstance> A = S->OperatorAnimClass.LoadSynchronous())
	{
		GetMesh()->SetAnimInstanceClass(A);
	}
}

void ABrechePlayer::OnWeaponChanged()
{
	Super::OnWeaponChanged();
	if (Weapons.IsValidIndex(Current))
	{
		ArmsGun->SetStaticMesh(BrecheAssets::WeaponMesh(Weapon().Id));
	}
}

void ABrechePlayer::Setup(ABrecheGameMode* InGame, EBrecheSide InSide, FName InOp, FName Primary, const FString& InName)
{
	Super::Setup(InGame, InSide, InOp, Primary, InName);
	ApplyTint(Arms);
}

FVector ABrechePlayer::AimDirection() const
{
	return Camera->GetForwardVector();
}

void ABrechePlayer::Say(const FString& Text, float Seconds)
{
	Message = Text;
	MessageUntil = Clock() + Seconds;
}

// ---------------------------------------------------------------- input

void ABrechePlayer::BuildInput()
{
	if (Context)
	{
		return;
	}
	const bool bAzerty = UBrecheSettings::Get()->bAzerty;
	Context = NewObject<UInputMappingContext>(this, "BrecheControls");
	auto Make = [this](FName Name, EInputActionValueType Type) -> UInputAction*
	{
		UInputAction* A = NewObject<UInputAction>(this, Name);
		A->ValueType = Type;
		Actions.Add(Name, A);
		return A;
	};
	auto Bind = [this](UInputAction* A, const FKey& Key, bool bSwizzle = false, bool bNegate = false)
	{
		FEnhancedActionKeyMapping& M = Context->MapKey(A, Key);
		if (bSwizzle)
		{
			M.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(this));  // YXZ: the key drives Y
		}
		if (bNegate)
		{
			M.Modifiers.Add(NewObject<UInputModifierNegate>(this));
		}
	};
	using EV = EInputActionValueType;

	UInputAction* MoveA = Make("Move", EV::Axis2D);
	Bind(MoveA, bAzerty ? EKeys::Z : EKeys::W, true);
	Bind(MoveA, EKeys::S, true, true);
	Bind(MoveA, bAzerty ? EKeys::Q : EKeys::A, false, true);
	Bind(MoveA, EKeys::D);
	Bind(Make("Look", EV::Axis2D), EKeys::Mouse2D);
	Bind(Make("Fire", EV::Boolean), EKeys::LeftMouseButton);
	Bind(Make("Aim", EV::Boolean), EKeys::RightMouseButton);
	Bind(Make("Sprint", EV::Boolean), EKeys::LeftShift);
	UInputAction* Crouch = Make("Crouch", EV::Boolean);
	Bind(Crouch, EKeys::C);
	Bind(Crouch, EKeys::LeftControl);
	Bind(Make("LeanLeft", EV::Boolean), bAzerty ? EKeys::A : EKeys::Q);
	Bind(Make("LeanRight", EV::Boolean), EKeys::E);
	Bind(Make("Reload", EV::Boolean), EKeys::R);
	Bind(Make("Interact", EV::Boolean), EKeys::F);
	Bind(Make("Melee", EV::Boolean), EKeys::V);
	Bind(Make("ShortenPrep", EV::Boolean), EKeys::N);
	UInputAction* PauseA = Make("Pause", EV::Boolean);
	Bind(PauseA, EKeys::Escape);
	Bind(PauseA, EKeys::P);
	PauseA->bTriggerWhenPaused = true;  // Échap also closes the pause menu
	// French keyboards send the top row as & é " ' unless shifted: bind both.
	UInputAction* Primary = Make("Primary", EV::Boolean);
	Bind(Primary, EKeys::One);
	Bind(Primary, EKeys::Ampersand);
	UInputAction* Secondary = Make("Secondary", EV::Boolean);
	Bind(Secondary, EKeys::Two);
	Bind(Secondary, EKeys::E_AccentAigu);
}

void ABrechePlayer::SetupPlayerInputComponent(UInputComponent* Input)
{
	Super::SetupPlayerInputComponent(Input);
	BuildInput();
	UEnhancedInputComponent* In = CastChecked<UEnhancedInputComponent>(Input);
	auto A = [this](FName N) { return Actions[N].Get(); };
	using T = ETriggerEvent;
	In->BindAction(A("Move"), T::Triggered, this, &ABrechePlayer::Move);
	In->BindAction(A("Move"), T::Completed, this, &ABrechePlayer::Move);
	In->BindAction(A("Look"), T::Triggered, this, &ABrechePlayer::Look);
	auto Hold = [&](FName N, bool* Flag)
	{
		In->BindActionValueLambda(A(N), T::Started, [Flag](const FInputActionValue&) { *Flag = true; });
		In->BindActionValueLambda(A(N), T::Completed, [Flag](const FInputActionValue&) { *Flag = false; });
	};
	Hold("Fire", &bFireHeld);
	Hold("Aim", &bAimHeld);
	Hold("Sprint", &bSprintHeld);
	Hold("LeanLeft", &bLeanLeft);
	Hold("Interact", &bInteractHeld);
	Hold("LeanRight", &bLeanRight);
	In->BindActionValueLambda(A("Fire"), T::Started, [this](const FInputActionValue&)
	{
		if (bAlive) TryFire();
		else CycleSpectateTarget(1);
	});
	In->BindActionValueLambda(A("Aim"), T::Started, [this](const FInputActionValue&)
	{
		if (!bAlive) CycleSpectateTarget(-1);
	});
	In->BindAction(A("Reload"), T::Started, this, &ABrechePlayer::Reload);
	In->BindAction(A("Crouch"), T::Started, this, &ABrechePlayer::ToggleCrouch);
	In->BindAction(A("Interact"), T::Started, this, &ABrechePlayer::Interact);
	In->BindActionValueLambda(A("Pause"), T::Started, [this](const FInputActionValue&) { if (Game) Game->TogglePause(); });
	In->BindActionValueLambda(A("ShortenPrep"), T::Started, [this](const FInputActionValue&)
	{
		if (Game && Game->ShortenPreparation())
		{
			Say(TEXT("Préparation écourtée"), 2.f);
		}
	});
	In->BindActionValueLambda(A("Melee"), T::Started, [this](const FInputActionValue&)
	{
		if (bAlive && BusyAction.IsNone())
		{
			Melee();
		}
	});
	In->BindActionValueLambda(A("Primary"), T::Started, [this](const FInputActionValue&) { SwitchWeapon(0); });
	In->BindActionValueLambda(A("Secondary"), T::Started, [this](const FInputActionValue&) { SwitchWeapon(1); });
}

void ABrechePlayer::PawnClientRestart()
{
	Super::PawnClientRestart();
	BuildInput();
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		// MouseLook applies its own gain to relative movement. Do not multiply by
		// inherited legacy MouseX/MouseY settings or dead-zone the combined axis.
		if (UPlayerInput* PlayerInput = PC->PlayerInput)
		{
			FInputAxisProperties Raw;
			Raw.DeadZone = 0.f;
			Raw.Exponent = 1.f;
			Raw.Sensitivity = 1.f;
			Raw.bInvert = false;
			PlayerInput->SetAxisProperties(EKeys::MouseX, Raw);
			PlayerInput->SetAxisProperties(EKeys::MouseY, Raw);
			PlayerInput->SetAxisProperties(EKeys::Mouse2D, Raw);
		}
		if (auto* Sub = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Sub->ClearAllMappings();
			Sub->AddMappingContext(Context, 0);
		}
		PC->SetInputMode(FInputModeGameOnly());
		PC->bShowMouseCursor = false;
	}
}

void ABrechePlayer::Move(const FInputActionValue& V)
{
	MoveInput = V.Get<FVector2D>();
}

void ABrechePlayer::Look(const FInputActionValue& V)
{
	const float Sensitivity = BrecheMouseLook::ClampSensitivity(UBrecheSettings::Get()->MouseSensitivity);
	FVector2D Rel = V.Get<FVector2D>() * BrecheMouseLook::HipDegreesPerCount(Sensitivity);
	if (!bAlive)
	{
		SpectateYaw = FRotator::NormalizeAxis(SpectateYaw + Rel.X);
		return;
	}
	const float Zoom = Weapons.IsValidIndex(Current) ? Weapon().Data->Zoom : 1.f;
	Rel *= BrecheMouseLook::AimMultiplier(Ads, Zoom);
	if (AController* C = GetController())
	{
		FRotator R = C->GetControlRotation();
		R.Yaw += Rel.X;
		C->SetControlRotation(R);
	}
	// Mouse up is +Y: pitch up. Pulling down against the climb pays off the recoil that would come back.
	Pitch = FMath::Clamp(Pitch + Rel.Y, -83.f, 83.f);
	if (Rel.Y < 0.f)
	{
		RecoilDebt = FMath::Max(RecoilDebt + Rel.Y, 0.f);
	}
}

void ABrechePlayer::Reload()
{
	if (bAlive && Weapon().StartReload())
	{
		BrecheAssets::Play3D(this, "reload", GetActorLocation() + FVector(0, 0, 50.f), -4.f, 18.f);
	}
}

void ABrechePlayer::ToggleCrouch()
{
	if (bAlive)
	{
		bCrouching = !bCrouching;
	}
}

// ---------------------------------------------------------------- frame

void ABrechePlayer::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bAlive)
	{
		UpdateSpectatorView();
		return;
	}
	if (!Game)
	{
		UpdateView(Dt);
		return;
	}
	WeaponClearance = CloseToWall();
	bSprinting = bSprintHeld && MoveInput.Y > 0.3f && !bAiming && BusyAction.IsNone() && !bLegWound;
	if (bSprinting)
	{
		bCrouching = false;
	}
	bAiming = bAimHeld && BusyAction.IsNone() && !bSprinting && !Weapon().Reloading() && WeaponClearance < 0.45f;
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = MoveSpeed() * (bSprinting ? 1.45f : 1.f);
	// Weight: getting going takes a moment, sprinting longer, stopping a little less; the air barely steers.
	Move->MaxAcceleration = bSprinting ? 550.f : 850.f;
	const FRotator Yaw(0, GetControlRotation().Yaw, 0);
	const FVector Wish = Yaw.RotateVector(FVector(MoveInput.Y, MoveInput.X, 0)).GetClampedToMaxSize(1.f);
	AddMovementInput(Wish);

	float LeanTarget = 0.f;
	if (!bSprinting)
	{
		LeanTarget = bLeanLeft ? -1.f : (bLeanRight ? 1.f : 0.f);
	}
	Lean = FMath::FInterpConstantTo(Lean, LeanTarget, Dt, 5.f);
	if (bFireHeld && Weapon().Data->bAuto)
	{
		TryFire();
	}
	UpdateInteraction(Dt);
	UpdateView(Dt);
}

void ABrechePlayer::UpdateView(float Dt)
{
	Ads = FMath::FInterpConstantTo(Ads, bAiming ? 1.f : 0.f, Dt, 7.f);
	// Recoil recovery: after a burst the muzzle settles back down part of the way it climbed.
	if (Weapons.Num() && Weapon().SinceShot > 0.1f && RecoilDebt > 0.f)
	{
		const float Back = RecoilDebt * FMath::Min(Dt * 7.f, 1.f);
		RecoilDebt -= Back;
		Pitch = FMath::Clamp(Pitch - Back * 0.6f, -83.f, 83.f);
	}
	const float Speed = GetVelocity().Size2D() / BRECHE_M;
	const float Walk = GetCharacterMovement()->IsMovingOnGround() ? FMath::Clamp(Speed / 3.5f, 0.f, 1.2f) * (1.f - Ads * 0.8f) : 0.f;
	Bob += Dt * Speed * 3.1f;
	const float BobZ = (FMath::Abs(FMath::Sin(Bob)) * 2.2f - 1.1f) * Walk;
	LandDip = FMath::FInterpConstantTo(LandDip, 0.f, Dt, 1.6f);
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Want(0, Lean * 32.f, EyeHeight() - Half + BobZ - LandDip * 16.f);
	Camera->SetRelativeLocation(FMath::VInterpTo(Camera->GetRelativeLocation(), Want, Dt, 12.f));
	// Suppressed: the view trembles; a wounded arm keeps a slow waver.
	const float Tremble = Suppression * 0.69f + (bArmWound ? 0.23f : 0.f);
	Shake = FMath::Vector2DInterpTo(Shake, FVector2D(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f)) * Tremble, Dt, 14.f);
	Camera->SetRelativeRotation(FRotator(Pitch + Shake.Y, Shake.X, Lean * 9.7f + FMath::Sin(Bob * 0.5f) * 0.23f * Walk));
	AimPitch = Pitch;
	UpdateCameraFov();
	DamageFlash = FMath::Max(DamageFlash - Dt * 1.5f, 0.f);
}

void ABrechePlayer::UpdateCameraFov()
{
	// Vertical field of view as in Godot; Unreal's is horizontal.
	float Aspect = 16.f / 9.f;
	if (GEngine && GEngine->GameViewport)
	{
		FVector2D Size;
		GEngine->GameViewport->GetViewportSize(Size);
		if (Size.Y > 0.f)
		{
			Aspect = Size.X / Size.Y;
		}
	}
	float VFov = UBrecheSettings::Get()->VerticalFov;
	if (Weapons.Num())
	{
		VFov = FMath::Lerp(VFov, VFov / Weapon().Data->Zoom, Ads);
	}
	Camera->SetFieldOfView(FMath::RadiansToDegrees(2.f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(VFov) * 0.5f) * Aspect)));
}

void ABrechePlayer::Die(ABrecheCombatant* Killer, bool bHeadshot)
{
	if (!bAlive)
	{
		return;
	}
	EliminatedView = Camera->GetComponentTransform();
	Super::Die(Killer, bHeadshot);
	ClearHeldInput();
	Ads = 0.f;
	// Hide both meshes; hiding only the arms' render state can leave the attached mesh visible.
	Arms->SetVisibility(false, true);
	ArmsGun->SetVisibility(false);
	CycleSpectateTarget(1);
	UpdateSpectatorView();
}

const ABrecheCombatant* ABrechePlayer::GetSpectateTarget() const
{
	const ABrecheCombatant* Target = SpectateTarget.Get();
	return !bAlive && Target && Target != this && Target->bAlive && Target->Side == Side ? Target : nullptr;
}

void ABrechePlayer::CycleSpectateTarget(int32 Direction)
{
	if (bAlive || !Game)
	{
		return;
	}
	const TArray<ABrecheCombatant*> Teammates = Game->AliveOf(Side);
	const int32 Count = Teammates.Num();
	if (Count == 0)
	{
		SpectateTarget.Reset();
		return;
	}
	const int32 CurrentIndex = Teammates.IndexOfByKey(SpectateTarget.Get());
	const int32 Step = Direction < 0 ? -1 : 1;
	const int32 NextIndex = CurrentIndex == INDEX_NONE
		? (Step > 0 ? 0 : Count - 1)
		: (CurrentIndex + Step + Count) % Count;
	SpectateTarget = Teammates[NextIndex];
}

void ABrechePlayer::UpdateSpectatorView()
{
	if (!GetSpectateTarget())
	{
		CycleSpectateTarget(1);
	}
	UpdateCameraFov();
	const ABrecheCombatant* Target = GetSpectateTarget();
	if (!Target)
	{
		// No free-roaming view: stay at the elimination view until the new pawn spawns.
		Camera->SetWorldTransform(EliminatedView);
		return;
	}
	const float HalfHeight = Target->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Focus = Target->GetActorLocation() + FVector(0, 0, Target->EyeHeight() - HalfHeight);
	const FRotator Orbit(0, Target->GetActorRotation().Yaw + SpectateYaw, 0);
	const FVector Desired = Focus - Orbit.Vector() * 260.f + FVector(0, 0, 50.f);
	FVector Eye = Desired;
	FHitResult Hit;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(BrecheSpectatorCamera), true, this);
	for (const ABrecheCombatant* C : Game->Combatants)
	{
		if (IsValid(C))
		{
			Query.AddIgnoredActor(C);
		}
	}
	if (GetWorld()->SweepSingleByChannel(Hit, Focus, Desired, FQuat::Identity, ECC_Camera,
		FCollisionShape::MakeSphere(12.f), Query))
	{
		// Keep the sphere on the teammate's side of the obstruction, even in a tight corner.
		Eye = Focus + (Desired - Focus) * FMath::Max(0.f, Hit.Time - 0.02f);
	}
	const FVector View = Focus - Eye;
	Camera->SetWorldLocationAndRotation(Eye, View.IsNearlyZero() ? Orbit : View.Rotation());
}

float ABrechePlayer::CloseToWall() const
{
	// 0 far, 1 with the muzzle against a wall: the gun lowers and won't fire past 0.92.
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BrecheClearance), false, this);
	const FVector From = Camera->GetComponentLocation();
	const float Len = 30.f + 60.f;
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, From + AimDirection() * Len, ECC_Sight, Q))
	{
		return 1.f - Hit.Distance / Len;
	}
	return 0.f;
}

void ABrechePlayer::TryFire()
{
	if (!bAlive || !BusyAction.IsNone() || WeaponClearance > 0.92f || !Game || !Game->Running())
	{
		return;
	}
	FBrecheWeapon& W = Weapon();
	if (W.Ammo <= 0 && W.ReloadLeft <= 0.f)
	{
		if (W.StartReload())
		{
			BrecheAssets::Play3D(this, "reload", GetActorLocation() + FVector(0, 0, 50.f), -4.f, 18.f);
		}
		else
		{
			BrecheAssets::Play2D(this, "empty_click", -6.f);
		}
		return;
	}
	if (!W.CanFire())
	{
		return;
	}
	const float Moving = FMath::Clamp(GetVelocity().Size2D() / (3.5f * BRECHE_M), 0.f, 1.f);
	float Spread = FMath::Lerp(W.Data->Spread * (1.f + Moving * 0.7f), W.Data->AdsSpread, Ads) + W.Bloom * FMath::Lerp(1.f, 0.35f, Ads);
	if (bCrouching)
	{
		Spread *= 0.8f;
	}
	Spread *= (1.f + Suppression * 0.6f) * (bArmWound ? 1.3f : 1.f);
	Fire(Camera->GetComponentLocation(), AimDirection(), Spread);
	if (ArmsGun->GetStaticMesh() && ArmsGun->DoesSocketExist("Muzzle"))
	{
		BrecheAssets::Effect(this, *FString::Printf(TEXT("muzzle_%s"), *W.Id.ToString()), ArmsGun->GetSocketLocation("Muzzle"), ArmsGun->GetSocketRotation("Muzzle"));
	}
	const FVector2D Kick = W.NextRecoil() * FMath::Lerp(1.f, 0.75f, Ads) * (bCrouching ? 0.8f : 1.f) * (bArmWound ? 1.25f : 1.f);
	Pitch = FMath::Clamp(Pitch + Kick.Y, -83.f, 83.f);
	RecoilDebt += Kick.Y;
	if (AController* C = GetController())
	{
		FRotator R = C->GetControlRotation();
		R.Yaw += Kick.X;
		C->SetControlRotation(R);
	}
}

void ABrechePlayer::UpdateInteraction(float Dt)
{
	InteractHint.Reset();
	InteractTarget.Reset();
	ABrecheWall* Panel = nullptr;
	FHitResult Hit;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BrecheInteract), false, this);
	const FVector From = Camera->GetComponentLocation();
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, From + AimDirection() * InteractRange, ECC_Bullet, Q))
	{
		if (ABrecheDoor* Door = Cast<ABrecheDoor>(Hit.GetActor()))
		{
			InteractTarget = Door;
			InteractHint = Door->IsOpen() ? TEXT("F : Fermer la porte") : TEXT("F : Ouvrir la porte");
		}
		else if (ABrecheWall* W = Cast<ABrecheWall>(Hit.GetActor()))
		{
			if (Side == EBrecheSide::Defense && Game && Game->Reinforcements[static_cast<int32>(Side)] > 0 && W->CanReinforce())
			{
				Panel = W;
			}
		}
	}
	// Reinforcing, as in Godot: hold the key 3 s (1.5 s for Rempart) while facing the wall.
	const int32 Left = Game ? Game->Reinforcements[static_cast<int32>(Side)] : 0;
	if (!Panel || !bInteractHeld || !bAlive)
	{
		if (Panel)
		{
			InteractHint = FString::Printf(TEXT("Maintenir F : Renforcer le mur (%d restants)"), Left);
		}
		if (BusyAction == "reinforce")
		{
			BusyAction = NAME_None;
		}
		ReinforceTarget.Reset();
		InteractTime = 0.f;
		InteractProgress = 0.f;
		return;
	}
	if (ReinforceTarget.Get() != Panel)
	{
		ReinforceTarget = Panel;
		InteractTime = 0.f;
	}
	const float Duration = OpId == "rempart" ? 1.5f : 3.f;
	BusyAction = "reinforce";
	InteractTime += Dt;
	InteractProgress = FMath::Min(InteractTime / Duration, 1.f);
	InteractHint = FString::Printf(TEXT("Renforcement du mur (%d restants)"), Left);
	if (InteractTime >= Duration)
	{
		Game->Reinforcements[static_cast<int32>(Side)] -= 1;
		Panel->Reinforce(GetActorLocation());
		Score += 10;
		BusyAction = NAME_None;
		ReinforceTarget.Reset();
		InteractTime = 0.f;
		InteractProgress = 0.f;
	}
}

void ABrechePlayer::Interact()
{
	if (ABrecheDoor* Door = Cast<ABrecheDoor>(InteractTarget.Get()))
	{
		Door->Toggle();
	}
}

void ABrechePlayer::OnSuppressed(float Amount, const FVector& At)
{
	if (Clock() - WhizAt > 0.07f)
	{
		WhizAt = Clock();
		BrecheAssets::Play3D(this, "whiz", At, -4.f + Amount * 10.f, 8.f, FMath::FRandRange(0.9f, 1.15f));
	}
}

void ABrechePlayer::OnDamaged(float Amount, ABrecheCombatant* Attacker)
{
	DamageFlash = 1.f;
	if (Attacker)
	{
		DamageDir = (Attacker->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
	}
	BrecheAssets::Play2D(this, "hurt", -4.f);
}

void ABrechePlayer::OnLanded(float SpeedMs)
{
	LandDip = FMath::Clamp((SpeedMs - 3.f) / 6.f, 0.2f, 1.f);
}

void ABrechePlayer::ClearHeldInput()
{
	MoveInput = FVector2D::ZeroVector;
	bFireHeld = bAimHeld = bSprintHeld = bLeanLeft = bLeanRight = bInteractHeld = false;
}
