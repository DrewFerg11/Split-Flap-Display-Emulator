from tools.verify_i2c_core import expected_result


def test_base_must_fail_for_the_specific_core_mismatch():
    mismatch = "I2C core mismatch: bus=1 init=1 movement=0 task=bus2Move"
    assert expected_result("base", True, 3, mismatch)
    assert not expected_result("base", True, 3, "unrelated runtime failure")
    assert not expected_result("base", True, 0, mismatch)


def test_candidate_requires_success_and_both_core_matches():
    first = "I2C core match: bus=0 init=1 movement=1 task=bus1Move"
    second = "I2C core match: bus=1 init=0 movement=0 task=bus2Move"
    assert expected_result("candidate", True, 0, first + "\n" + second)
    assert not expected_result("candidate", True, 0, first)
    assert not expected_result("candidate", True, 3, first + "\n" + second)
    assert not expected_result("candidate", True, 0, first + second + " I2C core mismatch")


def test_control_requires_normal_success():
    assert expected_result("base", False, 0, "")
    assert not expected_result("base", False, 3, "")
