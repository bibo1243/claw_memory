#!/usr/bin/env python3
"""按批次計算既有持倉的計畫回吐與成本損益；不更新行情或訂單。"""
import argparse,json,sys
from decimal import Decimal
from risk_plan import number,InputError

def calculate(data):
    if not isinstance(data,dict):raise InputError('輸入必須是JSON物件')
    currency=data.get('currency')
    if not isinstance(currency,str) or not currency.strip():raise InputError('請指定所有部位共用的計價幣別')
    batches=data.get('batches')
    if not isinstance(batches,list) or not batches:raise InputError('請提供非空batches批次清單')
    rows=[];cost_total=Decimal(0);value_total=Decimal(0);exit_total=Decimal(0)
    for i,b in enumerate(batches):
        if not isinstance(b,dict):raise InputError(f'第{i+1}批不是物件')
        qty=number(b,'quantity',positive=True);cost=number(b,'cost_per_share',positive=True)
        price=number(b,'current_price',positive=True);stop=number(b,'stop',positive=True)
        if stop>=price:raise InputError(f'第{i+1}批止損已觸發或高於現價，先處理觸發狀態，勿當未觸發保護計算')
        fees=number(b,'estimated_exit_cost',0);slip=number(b,'adverse_slippage_per_share',0)
        if slip>stop:raise InputError(f'第{i+1}批滑價大於止損價')
        value=qty*price;basis=qty*cost;exit_value=qty*(stop-slip)-fees
        if exit_value<0:raise InputError(f'第{i+1}批退出成本超過估計所得')
        cost_total+=basis;value_total+=value;exit_total+=exit_value
        rows.append({'label':str(b.get('label',i+1)),'quantity':str(qty),'marked_value':str(value),'planned_net_exit_value':str(exit_value),'giveback_from_current_value':str(value-exit_value),'net_profit_if_filled_as_estimated':str(exit_value-basis),'return_on_cost_pct_if_filled':str((exit_value/basis-1)*100)})
    giveback=value_total-exit_total
    result={'currency':currency.strip(),'batches':rows,'cost_basis_total':str(cost_total),'marked_value_total':str(value_total),'unrealized_profit_before_exit_cost':str(value_total-cost_total),'planned_net_exit_value_total':str(exit_total),'planned_giveback_from_current_value':str(giveback),'planned_net_profit_on_original_cost':str(exit_total-cost_total),'planned_return_on_cost_pct':str((exit_total/cost_total-1)*100),'limitations':['所有欄位須先換成同一幣別；成本基礎應已含過往買入費用。','數量可以含已確認可交易的碎股；本工具不驗證市場交易單位。','計畫止損不保證成交，跳空、稅費與匯率可使實際損益不同。','總計不代表不同股票的風險獨立，亦未估計相關性或最大回撤。']}
    if 'account_equity' in data:result['planned_giveback_as_account_equity_pct']=str(giveback/number(data,'account_equity',positive=True)*100)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',nargs='?');a=p.parse_args()
    try:
        if a.input:
            with open(a.input) as f:d=json.load(f)
        else:d=json.load(sys.stdin)
        print(json.dumps(calculate(d),ensure_ascii=False,indent=2))
    except (InputError,json.JSONDecodeError,OSError) as e:print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
