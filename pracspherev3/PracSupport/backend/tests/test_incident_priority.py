from app.modules.incidents.service import calculate_priority


def test_priority_matrix():

    assert calculate_priority(
        1,
        1,
    ) == 1

    assert calculate_priority(
        1,
        2,
    ) == 2

    assert calculate_priority(
        2,
        2,
    ) == 3

    assert calculate_priority(
        3,
        3,
    ) == 4
