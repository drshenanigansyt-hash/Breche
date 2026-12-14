#pragma once

// Mouse2D already supplies movement since the last input update, not a velocity.
namespace BrecheMouseLook
{
	inline constexpr float MinSensitivity = 0.01f;
	inline constexpr float MaxSensitivity = 2.40f;

	constexpr float HipDegreesPerCount(float Sensitivity)
	{
		// 0.12 is about 33 cm per turn at 800 counts/inch, before any device scaling.
		return Sensitivity * 0.2864788976f;
	}

	constexpr float AimMultiplier(float AimBlend, float Zoom)
	{
		const float Alpha = AimBlend < 0.f ? 0.f : (AimBlend > 1.f ? 1.f : AimBlend);
		const float SafeZoom = Zoom < 1.f ? 1.f : Zoom;
		return 1.f + Alpha * (0.91f / SafeZoom - 1.f);
	}

	constexpr float ClampSensitivity(float Sensitivity)
	{
		return Sensitivity < MinSensitivity ? MinSensitivity : (Sensitivity > MaxSensitivity ? MaxSensitivity : Sensitivity);
	}
}
