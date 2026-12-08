"""以課堂算例與實際交易限制驗證計算，不驗證市場預測能力。"""
import sys,unittest
from pathlib import Path
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from risk_plan import calculate,InputError
from holding_risk import calculate as holding

class TradingCalculations(unittest.TestCase):
    def plan(self,**kw):
        d=dict(currency='USD',entry=100,stop=95,target=115,risk_budget=1000,available_cash=100000)
        d.update(kw);return calculate(d)
    def test_basic_budget(self):
        r=self.plan();self.assertEqual(r['quantity'],200);self.assertEqual(Decimal(r['planned_risk_including_costs']),1000);self.assertEqual(Decimal(r['reward_to_risk']),3)
    def test_cash_limits_quantity(self):self.assertEqual(self.plan(available_cash=999)['quantity'],9)
    def test_lot_rounding(self):self.assertEqual(self.plan(lot_size=100,risk_budget=999)['quantity'],100)
    def test_no_complete_lot(self):self.assertEqual(self.plan(lot_size=100,risk_budget=499)['quantity'],0)
    def test_position_cash_limit(self):self.assertEqual(self.plan(max_position_cash=5000)['quantity'],50)
    def test_support_buffer_exceeds_limit(self):self.assertFalse(self.plan(stop=94.9)['course_arithmetic_checks']['price_distance_within_beginner_5pct'])
    def test_five_percent_does_not_ensure_two_r(self):self.assertFalse(self.plan(target=108)['course_arithmetic_checks']['estimated_reward_at_least_twice_risk_after_costs'])
    def test_costs_can_break_two_r(self):
        r=self.plan(target=110,entry_fee_per_share=.1,stop_exit_fee_per_share=.1,target_exit_fee_per_share=.1)
        self.assertFalse(r['course_arithmetic_checks']['estimated_reward_at_least_twice_risk_after_costs']);self.assertLessEqual(Decimal(r['planned_risk_including_costs']),1000)
    def test_fixed_costs_and_cash(self):
        r=self.plan(fixed_entry_fee=10,fixed_exit_fee=20,available_cash=1000);self.assertEqual(r['quantity'],9);self.assertEqual(Decimal(r['cash_required']),910);self.assertEqual(Decimal(r['planned_risk_including_costs']),75)
    def test_invalid_values(self):
        for kw in [dict(entry=True),dict(stop='NaN'),dict(risk_budget='Infinity'),dict(lot_size=1.5),dict(stop=100),dict(target=99),dict(available_cash=-1)]:
            with self.subTest(kw=kw),self.assertRaises(InputError):self.plan(**kw)
    def test_no_positive_net_reward(self):self.assertEqual(self.plan(target=101,target_exit_fee_per_share=2)['status'],'不成立')
    def h(self,**kw):
        d=dict(currency='USD',batches=[dict(quantity=100,cost_per_share=100,current_price=120,stop=108)])
        d.update(kw);return holding(d)
    def test_profit_giveback_multiplication(self):self.assertEqual(Decimal(self.h()['planned_return_on_cost_pct']),8)
    def test_larger_giveback(self):
        r=self.h(batches=[dict(quantity=100,cost_per_share=100,current_price=150,stop=120)])
        self.assertEqual(Decimal(r['planned_return_on_cost_pct']),20)
    def test_weighted_split_stop(self):
        r=self.h(account_equity=20000,batches=[dict(quantity=50,cost_per_share=80,current_price=100,stop=96),dict(quantity=50,cost_per_share=80,current_price=100,stop=94)])
        self.assertEqual(Decimal(r['planned_giveback_from_current_value']),500);self.assertEqual(Decimal(r['planned_giveback_as_account_equity_pct']),Decimal('2.5'))
    def test_holding_exit_costs(self):
        r=self.h(batches=[dict(quantity=100,cost_per_share=100,current_price=120,stop=108,estimated_exit_cost=10,adverse_slippage_per_share=.1)])
        self.assertEqual(Decimal(r['planned_net_profit_on_original_cost']),780)
    def test_already_triggered_not_fake_protection(self):
        with self.assertRaises(InputError):self.h(batches=[dict(quantity=100,cost_per_share=100,current_price=100,stop=101)])

if __name__=='__main__':unittest.main()
