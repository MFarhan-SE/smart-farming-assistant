"""Profit report for fields and farmers."""
from exception import FarmError, InvalidInputError


class Report:
    def calculate_profit(self, field):
        return field.total_income - field.total_expense

    def profit_per_crop(self, field):
        """Profit of every crop of the field: its harvest income, minus its own
        expenses, minus an equal share of the fertilizer cost (fertilizer is
        bought for the whole field, so it is not tied to one crop).

        The values add up to the profit of the field.
        """
        names = ({c.name for c in field.crops}
                 | {h.crop.name for h in field.harvests}
                 | {e.crop.name for e in field.expenses})
        if not names:
            return {}
        income = {n: 0.0 for n in names}
        spent = {n: 0.0 for n in names}
        for h in field.harvests:
            income[h.crop.name] += h.income
        for e in field.expenses:
            spent[e.crop.name] += e.calculate_cost()
        fertilizer_share = field.total_fertilizer_cost / len(names)
        return {n: income[n] - spent[n] - fertilizer_share for n in sorted(names)}

    def generate_report(self, farmer):
        lines = [f"PROFIT REPORT - {farmer.name}", "=" * 40]
        for f in farmer.fields:
            lines.append(f"Field {f.field_id} ({f.area} acres, {f.soil_type})")
            lines.append(f"  Income : Rs {f.total_income:,.2f}")
            lines.append(f"  Expense: Rs {f.total_expense:,.2f}")
            lines.append(f"  Profit : Rs {self.calculate_profit(f):,.2f}")
            for name, profit in self.profit_per_crop(f).items():
                lines.append(f"    - {name}: Rs {profit:,.2f}")
        lines.append("=" * 40)
        lines.append(f"TOTAL PROFIT: Rs {farmer.total_profit:,.2f}")
        return "\n".join(lines)

    def plot_profit_chart(self, field, save_path=None):
        """Bar chart of profit per crop. Shows a window, or saves a PNG if
        `save_path` is given."""
        data = self.profit_per_crop(field)
        if not data:
            raise InvalidInputError("No data to plot for this field.")
        try:
            import matplotlib.pyplot as plt          # optional dependency
        except ImportError:
            raise FarmError("matplotlib is not installed, so no chart can be drawn.")
        figure, axes = plt.subplots()
        axes.bar(list(data.keys()), list(data.values()))
        axes.set_title(f"Profit per crop - Field {field.field_id}")
        axes.set_ylabel("Profit (Rs)")
        if save_path:
            figure.savefig(save_path)
            plt.close(figure)
        else:
            plt.show()
