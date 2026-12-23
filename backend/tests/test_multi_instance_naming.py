from app.evolution import _next_instance_display_name


def test_first_line_keeps_staff_name():
    assert _next_instance_display_name("Biju B", employee_has_instances=False, taken_names=set()) == "Biju B"


def test_second_line_gets_suffix_two():
    assert (
        _next_instance_display_name("Biju B", employee_has_instances=True, taken_names={"Biju B"})
        == "Biju B 2"
    )


def test_skips_taken_suffixes():
    taken = {"Biju B", "biju b 2", "Biju B 3"}
    assert _next_instance_display_name("Biju B", employee_has_instances=True, taken_names=taken) == "Biju B 4"


def test_existing_line_with_other_name_still_suffixes():
    assert (
        _next_instance_display_name("Care Desk", employee_has_instances=True, taken_names={"Care"})
        == "Care Desk 2"
    )
