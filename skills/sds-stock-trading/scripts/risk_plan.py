#!/usr/bin/env python3
"""計算做多交易的倉位與成本後風險，不取得行情、不送出交易。"""
import argparse,json,sys
from decimal import Decimal,InvalidOperation,ROUND_FLOOR

class InputError(ValueError):pass

def number(data,key,default=None,positive=False):
 value=data.get(key,default)
 if value is None or isinstance(value,bool):raise InputError(f'缺少或無效欄位：{key}')
 try:n=Decimal(str(value))
 except InvalidOperation:raise InputError(f'非數值：{key}')
 if not n.is_finite() or (n<=0 if positive else n<0):raise InputError(f'超出範圍：{key}')
 return n

def calculate(d):
 if not isinstance(d,dict):raise InputError('輸入必須是 JSON 物件')
 currency=d.get('currency')
 if not isinstance(currency,str) or not currency.strip():raise InputError('請指定同一計價幣別 currency')
 entry=number(d,'entry',positive=True);stop=number(d,'stop',positive=True);target=number(d,'target',positive=True)
 if not stop<entry<target:raise InputError('做多計畫必須符合 stop < entry < target')
 budget=number(d,'risk_budget',positive=True);cash=number(d,'available_cash',positive=True);lot=number(d,'lot_size',1,positive=True)
 if lot!=lot.to_integral_value():raise InputError('lot_size 必須是正整數股數')
 entry_fee=number(d,'entry_fee_per_share',0);stop_fee=number(d,'stop_exit_fee_per_share',0);target_fee=number(d,'target_exit_fee_per_share',0)
 slip=number(d,'adverse_slippage_per_share',0);fixed_buy=number(d,'fixed_entry_fee',0);fixed_sell=number(d,'fixed_exit_fee',0);fixed=fixed_buy+fixed_sell
 risk_per_share=entry-stop+entry_fee+stop_fee+slip
 reward_per_share=target-entry-entry_fee-target_fee-slip
 def round_lot(n):return max(Decimal(0),(n/lot).to_integral_value(rounding=ROUND_FLOOR)*lot)
 by_risk=round_lot((budget-fixed)/risk_per_share);by_cash=round_lot((cash-fixed_buy)/(entry+entry_fee));quantity=min(by_risk,by_cash)
 if 'max_position_cash' in d:quantity=min(quantity,round_lot((number(d,'max_position_cash')-fixed_buy)/(entry+entry_fee)))
 actual_risk=quantity*risk_per_share+fixed if quantity else Decimal(0);potential_reward=quantity*reward_per_share-fixed if quantity else Decimal(0);cash_required=quantity*(entry+entry_fee)+fixed_buy if quantity else Decimal(0)
 ratio=potential_reward/actual_risk if actual_risk else None
 result={'currency':currency.strip(),'quantity':int(quantity),'lot_size':int(lot),'price_stop_distance_pct':str((entry-stop)/entry*100),'risk_budget':str(budget),'cash_required':str(cash_required),'planned_risk_including_costs':str(actual_risk),'potential_reward_including_costs':str(potential_reward),'reward_to_risk':str(ratio) if ratio is not None else None,'breakeven_win_rate_pct':str(actual_risk/(actual_risk+potential_reward)*100) if quantity and potential_reward>0 else None,'status':'可供檢視' if quantity and potential_reward>0 else '不成立','limitations':['止損價不保證成交；跳空與流動性不足可能使實際損失更大。','本結果只計算輸入情境，不代表形態、量能或課程買點已通過。']}
 result['course_arithmetic_checks']={'price_distance_within_beginner_5pct':(entry-stop)/entry<=Decimal('0.05'),'estimated_reward_at_least_twice_risk_after_costs':ratio>=2 if ratio is not None else None}
 if quantity==0:result['reason']='風險、現金或單一持倉額度不足以買進一個交易單位'
 elif potential_reward<=0:result['reason']='計入成本後潛在報酬不為正'
 return result

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('input',nargs='?',help='JSON 檔路徑；省略則讀取標準輸入');a=ap.parse_args()
 try:
  if a.input:
   with open(a.input) as f:data=json.load(f)
  else:data=json.load(sys.stdin)
  print(json.dumps(calculate(data),ensure_ascii=False,indent=2))
 except (InputError,json.JSONDecodeError,OSError) as e:print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 2
 return 0
if __name__=='__main__':raise SystemExit(main())
