// Standalone: c++ -std=c++17 -Wall -Wextra -Werror unreal/Tools/test_mouse_look.cpp -o /tmp/breche-mouse-test
#include "../Source/Breche/Core/BrecheMouseLook.h"
#include <cassert>
#include <cmath>

int main()
{
	using namespace BrecheMouseLook;
	constexpr float Hip = HipDegreesPerCount(0.12f);
	static_assert(Hip > 0.034f && Hip < 0.035f);
	static_assert(HipDegreesPerCount(0.24f) == Hip * 2.f);
	static_assert(ClampSensitivity(0.f) == 0.01f);
	static_assert(ClampSensitivity(100.f) == 2.40f);
	static_assert(ClampSensitivity(0.12f) == 0.12f);
	static_assert(HipDegreesPerCount(MaxSensitivity) > 0.68f);
	static_assert(HipDegreesPerCount(MaxSensitivity) > 2.99f * HipDegreesPerCount(0.80f));
	static_assert(AimMultiplier(0.f, 2.f) == 1.f);
	static_assert(AimMultiplier(1.2f, 2.f) == AimMultiplier(1.f, 2.f));
	static_assert(AimMultiplier(-0.2f, 2.f) == 1.f);
	static_assert(AimMultiplier(1.f, 0.f) == AimMultiplier(1.f, 1.f));
	static_assert(AimMultiplier(1.f, 2.f) < AimMultiplier(1.f, 1.f));
	assert(std::abs(AimMultiplier(0.499f, 2.f) - AimMultiplier(0.501f, 2.f)) < 0.002f);
	const float OneUpdate = 800.f * Hip;
	const float TwoUpdates = (300.f * Hip) + (500.f * Hip);
	assert(std::abs(OneUpdate - TwoUpdates) < 0.0001f);
}
