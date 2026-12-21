"""金额值对象：内部 Decimal，出口固定两位小数。"""

from decimal import Decimal

from finops.domain.shared.money import Money, Share, as_decimal, money, share_of


class TestMoney:
    def test_float_input_is_converted_without_binary_noise(self):
        # 0.1 + 0.2 在 float 下是 0.30000000000000004，Decimal 路径不会
        total = Money.of(0.1) + Money.of(0.2)
        assert total.render() == "0.30"

    def test_render_rounds_half_up(self):
        assert Money.of("1.005").render() == "1.01"
        assert Money.of("2.5").render() == "2.50"

    def test_invalid_input_falls_back_to_zero(self):
        assert as_decimal("not-a-number") == Decimal("0")
        assert as_decimal(None) == Decimal("0")

    def test_subtraction_and_negation(self):
        assert (Money.of(10) - Money.of(3)).render() == "7.00"
        assert (-Money.of("2.25")).render() == "-2.25"

    def test_zero_helper(self):
        assert Money.zero().render() == "0.00"


class TestShare:
    def test_percentage_of_total(self):
        assert share_of(Decimal("25"), Decimal("100")) == Decimal("25.00")

    def test_zero_total_does_not_divide_by_zero(self):
        assert Share.of(Decimal("5"), Decimal("0")).pct == Decimal("0")

    def test_money_free_function(self):
        assert money(Decimal(Decimal("99.999"))) == "100.00"
