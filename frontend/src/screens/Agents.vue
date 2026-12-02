<template>
<section v-pre class="screen" id="sc-agent">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/agents</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav on"><span class="ic"></span>中介</div>
        <div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒</div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">财</span>张财务 · 财务</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>中介与规则配置</h1><div class="sub">在册 4 家 + 直客通道 1 ｜ 中介费为全局规则（可逐户覆盖）· 招商服务费按中介单独立档 ｜ 本年计提 ¥312,062.50 · 待支付 ¥108,406.25</div></div>
          <div class="acts">
            <button class="btn btn-o" onclick="agtToast('✓ 规则台账已导出（演示）· 含全局版本 + 中介级规则')">导出规则台账</button>
            <button class="btn btn-p" onclick="agtToast('✓ 已打开「新增中介」表单（演示）：类型 / 联系人 / 结算方式 / 保护期 / 规则继承方式')">＋ 新增中介</button>
          </div>
        </div>
        <div class="kpis">
          <div class="kpi"><div class="k">在册中介 / 个人代理</div><div class="v">4 <span style="font-size:12px;font-weight:400;color:#8a96ad">家 / 1 名</span></div></div>
          <div class="kpi"><div class="k">生效规则条数</div><div class="v">9 <span style="font-size:12px;font-weight:400;color:#8a96ad">条（全局 1 · 中介级 8）</span></div></div>
          <div class="kpi"><div class="k">本年累计计提</div><div class="v" style="color:var(--brand-dk)">¥312,062.50</div></div>
          <div class="kpi"><div class="k">待支付（应计未付）</div><div class="v" style="color:var(--warn)">¥108,406.25</div></div>
        </div>
        <div class="grid2">
          <div class="card">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">
              <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">全局中介费规则</span>
              <span style="font-size:11.5px;color:#8a96ad">月租金 × 月数（仅首签）· 中介可逐户覆盖</span>
              <span class="badge b-ok" style="margin-left:auto">V3 生效中</span>
            </div>
            <div class="dl">
              <span class="dt">计费公式</span><span class="dv mono">首签：月租金 × 月数</span><span></span>
              <span class="dt">月数（月）</span><span class="dv mono">1.5</span><span class="badge b-info">V2 为 1.0</span>
              <span class="dt">适用签次</span><span class="dv">仅首签（存在前序合同即按续约）</span><span></span>
              <span class="dt">续约计提</span><span class="dv mono">首签的 50%</span><span></span>
              <span class="dt">间隔判定</span><span class="dv mono">距上份合同结束 ＞ 90 天 → 人工确认</span><span class="badge b-warn">二选一</span>
              <span class="dt">基数字段</span><span class="dv mono">contract.monthly_rent（不含物业费、不含押金）</span><span></span>
              <span class="dt">支付节点</span><span class="dv">签约且首期款到账后 10 个工作日付 90%；开业满 6 个月付 10%</span><span></span>
              <span class="dt">退租冲回</span><span class="dv">按未履约月数比例抵扣（追索期 12 个月，红字出单）</span><span></span>
              <span class="dt">当前版本</span><span class="dv mono">V3 · 2026-01-01 起（V2 止于 2025-12-31）</span><span></span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
              <span style="font-size:11.5px;color:#8a96ad">例外覆盖：</span>
              <span class="badge b-warn" style="cursor:pointer" onclick="showAgent('A-011')">A-011 中介B · 月数 2.0</span>
              <span class="badge b-gray" style="cursor:pointer" onclick="showAgent('A-042')">A-042 ZZ企业服务 · 不出中介费</span>
              <span style="margin-left:auto;display:inline-flex;gap:8px">
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已进入规则编辑态（演示）：改动以「新增版本 + 回填 effective_to」方式留痕')">新增版本</button>
                <button class="btn btn-p btn-s" onclick="agtToast('✓ 该角色无权限（演示）：全局规则变更须「系统管理员」审批')">编辑</button>
              </span>
            </div>
            <div class="card t" style="margin-top:12px;padding:0;border:none">
              <table class="tb">
                <thead><tr><th>版本</th><th>生效区间</th><th class="num">月数</th><th class="num">续约比例</th><th>状态</th><th>操作</th></tr></thead>
                <tbody>
                  <tr><td class="mono">V1</td><td class="mono">2020-01-01 ~ 2023-12-31</td><td class="num">1.0</td><td class="num">50%</td><td><span class="badge b-gray">已失效</span></td><td class="lnk">查看</td></tr>
                  <tr><td class="mono">V2</td><td class="mono">2024-01-01 ~ 2025-12-31</td><td class="num">1.0</td><td class="num">50%</td><td><span class="badge b-gray">已失效</span></td><td class="lnk">查看</td></tr>
                  <tr><td class="mono">V3</td><td class="mono">2026-01-01 ~ 至今</td><td class="num">1.5</td><td class="num">50%</td><td><span class="badge b-ok">生效中</span></td><td class="lnk">查看</td></tr>
                </tbody>
              </table>
            </div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
              规则修订<b>不追溯历史单据</b>：新版本新增并生成新 effective_from，旧版本回填 effective_to，已出佣金单保留原口径；合同另行快照 agent_rule_ver。<br>
              同一合同命中多个规则版本时以<b>签署日</b>所在版本为准；无法自动判定时阻断并人工指定。
            </div>
          </div>
          <div class="card">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px">
              <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费 · 全局档位参考</span>
              <span style="font-size:11.5px;color:#8a96ad">单价 × 面积 × 天数 · 单中介可设默认值与上限</span>
            </div>
            <div class="dl">
              <span class="dt">计价公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
              <span class="dt">单日租金口径</span><span class="dv">签约租金 ÷ 合同总天数（已摊薄免租期）</span><span></span>
              <span class="dt">面积口径</span><span class="dv mono">计租面积（㎡）</span><span></span>
              <span class="dt">天数区间</span><span class="dv mono">30 天下限 / 45 中枢 / 60 上限</span><span></span>
              <span class="dt">特殊档</span><span class="dv mono">90 天（政府园区引进项目，需审批）</span><span class="badge b-warn">审批</span>
              <span class="dt">与中介费关系</span><span class="dv">可并存，分别对应不同服务内容</span><span></span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
            <div class="card t" style="padding:0;border:none">
              <table class="tb">
                <thead><tr><th>天数</th><th>档位</th><th>参考单日租金</th><th>默认</th><th>状态</th></tr></thead>
                <tbody>
                  <tr><td class="mono">30</td><td>下限</td><td class="mono">¥2.28</td><td>—</td><td><span class="badge b-ok">启用</span></td></tr>
                  <tr><td class="mono">45</td><td>中枢（推荐）</td><td class="mono">¥2.28</td><td><span class="badge b-info">● 默认</span></td><td><span class="badge b-ok">启用</span></td></tr>
                  <tr><td class="mono">60</td><td>上限</td><td class="mono">¥2.28</td><td>—</td><td><span class="badge b-ok">启用</span></td></tr>
                  <tr><td class="mono">90</td><td>政府园区</td><td class="mono">¥2.28</td><td>—</td><td><span class="badge b-warn">需审批</span></td></tr>
                </tbody>
              </table>
            </div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
              全局只给<b>档位参考与上下限</b>；每个中介在右侧维护自己的<b>默认天数 / 单价系数 / 上限</b>，落 commission.settle_no 单上时写死。<br>
              天数超过本中介上限 → 校验阻断并要求补充说明协议编号；同一合同命中多个方案 → 阻断并人工指定。
            </div>
          </div>
        </div>
        <div class="grid2o" style="margin-top:14px">
          <div class="card t">
            <div class="filters">
              <select class="sel"><option>类型：全部</option><option>中介机构</option><option>个人代理</option><option>直客通道</option></select>
              <select class="sel"><option>状态：全部</option><option>合作中</option><option>已暂停</option></select>
              <select class="sel"><option>结算方式：全部</option><option>月结</option><option>季结</option><option>半年结</option></select>
              <input class="inp" placeholder="搜索中介名称 / 编号 / 联系人" style="width:180px">
              <button class="btn btn-o btn-s" onclick="agtToast('✓ 查询已执行（演示数据，列表不变化）')">查询</button>
            </div>
            <table class="tb">
              <thead><tr><th>中介</th><th>类型</th><th>联系人</th><th>结算</th><th>保护期</th><th>状态</th><th class="num">在跟</th><th class="num">累计佣金</th><th>操作</th></tr></thead>
              <tbody>
                <tr class="agt-row on" data-agt="A-023" onclick="showAgent('A-023')"><td><b>XX代理</b><div class="mono" style="color:#8a96ad;font-size:10.5px">A-023</div></td><td>中介机构</td><td>王经理<div class="mono" style="color:#8a96ad;font-size:10.5px">138****0001</div></td><td class="mono">季结</td><td class="mono">6 个月</td><td><span class="badge b-ok">合作中</span></td><td class="num">2</td><td class="num">¥183,425.00</td><td class="lnk">规则</td></tr>
                <tr class="agt-row" data-agt="A-011" onclick="showAgent('A-011')"><td><b>中介B</b><div class="mono" style="color:#8a96ad;font-size:10.5px">A-011</div></td><td>个人代理</td><td>中介B<div class="mono" style="color:#8a96ad;font-size:10.5px">139****0011</div></td><td class="mono">月结</td><td class="mono">3 个月</td><td><span class="badge b-ok">合作中</span></td><td class="num">1</td><td class="num">¥62,400.00</td><td class="lnk">规则</td></tr>
                <tr class="agt-row" data-agt="A-031" onclick="showAgent('A-031')"><td><b>YY地产顾问</b><div class="mono" style="color:#8a96ad;font-size:10.5px">A-031</div></td><td>中介机构</td><td>李顾问<div class="mono" style="color:#8a96ad;font-size:10.5px">137****0031</div></td><td class="mono">半年结</td><td class="mono">6 个月</td><td><span class="badge b-info">新入驻</span></td><td class="num">0</td><td class="num">¥0.00</td><td class="lnk">规则</td></tr>
                <tr class="agt-row" data-agt="A-042" onclick="showAgent('A-042')"><td><b>ZZ企业服务</b><div class="mono" style="color:#8a96ad;font-size:10.5px">A-042</div></td><td>中介机构</td><td>周经理<div class="mono" style="color:#8a96ad;font-size:10.5px">136****0042</div></td><td class="mono">季结</td><td class="mono">12 个月</td><td><span class="badge b-warn">仅服务费</span></td><td class="num">1</td><td class="num">¥96,180.00</td><td class="lnk">规则</td></tr>
                <tr class="agt-row" data-agt="" onclick="showAgent('')"><td><b>直客（无中介）</b><div class="mono" style="color:#8a96ad;font-size:10.5px">—</div></td><td>直客通道</td><td>—<div class="mono" style="color:#8a96ad;font-size:10.5px">—</div></td><td class="mono">—</td><td class="mono">—</td><td><span class="badge b-gray">系统内置</span></td><td class="num">3</td><td class="num">¥0.00</td><td class="lnk">规则</td></tr>
              </tbody>
            </table>
            <div style="padding:10px 14px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">共 4 家中介 + 1 个直客通道（演示数据，非真实台账）｜ 点击任一行查看该中介的<b>中介费规则</b>与<b>招商服务费规则</b>；累计佣金为该中介全部已确认佣金单合计。</div>
          </div>
          <div class="card">
            <div class="agt-detail" id="ad-A-023">
              <h3>XX代理 <span class="badge b-info" style="margin-left:6px">A-023</span> <span class="badge b-ok" style="margin-left:4px">合作中</span></h3>
              <div style="font-size:11.5px;color:#8a96ad;margin:2px 0 10px">最近规则调整 2026-09-18 · 由「李招商」提交 · 演示数据</div>
              <div class="dl">
                <span class="dt">类型</span><span class="dv">中介机构（公司）</span><span></span>
                <span class="dt">主要联系人</span><span class="dv mono">王经理 · 138****0001</span><span class="badge b-info">结算对接</span>
                <span class="dt">结算方式</span><span class="dv mono">季结</span><span></span>
                <span class="dt">保护期</span><span class="dv mono">6 个月</span><span></span>
                <span class="dt">合作起始</span><span class="dv mono">2024-03-01</span><span></span>
                <span class="dt">在跟合同</span><span class="dv mono">2 份（在租 2）</span><span></span>
                <span class="dt">累计佣金</span><span class="dv mono">¥183,425.00</span><span class="badge b-ok">已结清 92%</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费规则</span><span class="badge b-ok">继承全局 V3</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已切换为「自定义覆盖」（演示）：需填覆盖依据并留痕')">转为覆盖</span>
              </div>
              <div class="dl">
                <span class="dt">计费公式</span><span class="dv mono">月租金 × 月数</span><span></span>
                <span class="dt">月数</span><span class="dv mono">1.5</span><span class="badge b-gray">全局默认</span>
                <span class="dt">适用签次</span><span class="dv">仅首签</span><span></span>
                <span class="dt">续约计提</span><span class="dv mono">首签的 50%</span><span></span>
                <span class="dt">间隔判定</span><span class="dv mono">＞ 90 天 → 人工确认</span><span></span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费规则</span><span class="badge b-warn">专属（本中介独立配置）</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已打开「招商服务费规则」编辑（演示）：改动以新版本生效，历史单不回改')">编辑</span>
              </div>
              <div class="dl">
                <span class="dt">计价公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
                <span class="dt">单日租金口径</span><span class="dv">摊薄免租后</span><span></span>
                <span class="dt">面积口径</span><span class="dv mono">计租面积（㎡）</span><span></span>
                <span class="dt">默认天数</span><span class="dv mono">45 天</span><span class="badge b-info">中枢档</span>
                <span class="dt">单价系数</span><span class="dv mono">1.00</span><span></span>
                <span class="dt">天数上限</span><span class="dv mono">60 天</span><span class="badge b-ok">超限需审批</span>
                <span class="dt">最近调整</span><span class="dv mono">2026-09-18（45 ← 40）</span><span></span>
              </div>
              <div class="card t" style="margin-top:10px;padding:0;border:none">
                <table class="tb">
                  <thead><tr><th>天数</th><th>档位</th><th class="num">参考单日租金</th><th>默认</th><th>状态</th></tr></thead>
                  <tbody>
                    <tr><td class="mono">30</td><td>下限</td><td class="num mono">¥2.28</td><td>—</td><td><span class="badge b-ok">启用</span></td></tr>
                    <tr><td class="mono">45</td><td>中枢</td><td class="num mono">¥2.28</td><td><span class="badge b-info">● 默认</span></td><td><span class="badge b-ok">启用</span></td></tr>
                    <tr><td class="mono">60</td><td>上限</td><td class="num mono">¥2.28</td><td>—</td><td><span class="badge b-ok">启用</span></td></tr>
                  </tbody>
                </table>
              </div>
              <div style="display:flex;gap:8px;margin-top:12px">
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已创建待生效新版本（演示）：原版本回填 effective_to，旧单不追溯')">新增版本</button>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已导出该中介规则明细（演示）')">导出明细</button>
                <span style="flex:1"></span>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已置为暂停合作（演示）：在跟合同保持不变，新合同不可再选该中介')">暂停合作</button>
              </div>
            </div>
            <div class="agt-detail" id="ad-A-011" style="display:none">
              <h3>中介B <span class="badge b-info" style="margin-left:6px">A-011</span> <span class="badge b-ok" style="margin-left:4px">合作中</span></h3>
              <div style="font-size:11.5px;color:#8a96ad;margin:2px 0 10px">最近规则调整 2025-11-06 · 由「李招商」提交 · 演示数据</div>
              <div class="dl">
                <span class="dt">类型</span><span class="dv">个人代理</span><span></span>
                <span class="dt">主要联系人</span><span class="dv mono">中介B · 139****0011</span><span class="badge b-info">本人</span>
                <span class="dt">结算方式</span><span class="dv mono">月结</span><span></span>
                <span class="dt">保护期</span><span class="dv mono">3 个月</span><span></span>
                <span class="dt">合作起始</span><span class="dv mono">2023-06-15</span><span></span>
                <span class="dt">在跟合同</span><span class="dv mono">1 份（在租 1）</span><span></span>
                <span class="dt">累计佣金</span><span class="dv mono">¥62,400.00</span><span class="badge b-warn">待结算 100%</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费规则</span><span class="badge b-warn">自定义覆盖</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已恢复继承全局 V3（演示）：覆盖记录留存为已失效版本')">恢复继承</span>
              </div>
              <div class="dl">
                <span class="dt">计费公式</span><span class="dv mono">月租金 × 月数</span><span></span>
                <span class="dt">月数</span><span class="dv mono">2.0</span><span class="badge b-warn">≠ 全局 1.5</span>
                <span class="dt">适用签次</span><span class="dv">仅首签</span><span></span>
                <span class="dt">续约计提</span><span class="dv mono">首签的 50%</span><span></span>
                <span class="dt">覆盖依据</span><span class="dv mono">补充协议 XY-2025-11</span><span class="badge b-info">已归档</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费规则</span><span class="badge b-gray">不适用（本中介不出招商服务费）</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已启用招商服务费（演示）：启用后须补录默认天数与上限')">启用</span>
              </div>
              <div class="warnbar">该中介仅按<b>中介费</b>出单；若合同同时录入招商服务费，计提时校验阻断并提示「该渠道未开通招商服务费」。</div>
              <div style="display:flex;gap:8px;margin-top:12px">
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已创建待生效新版本（演示）：原版本回填 effective_to，旧单不追溯')">新增版本</button>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已导出该中介规则明细（演示）')">导出明细</button>
                <span style="flex:1"></span>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已置为暂停合作（演示）：在跟合同保持不变，新合同不可再选该中介')">暂停合作</button>
              </div>
            </div>
            <div class="agt-detail" id="ad-A-031" style="display:none">
              <h3>YY地产顾问 <span class="badge b-info" style="margin-left:6px">A-031</span> <span class="badge b-info" style="margin-left:4px">新入驻</span></h3>
              <div style="font-size:11.5px;color:#8a96ad;margin:2px 0 10px">规则建档 2026-08-22 · 由「李招商」提交 · 演示数据</div>
              <div class="dl">
                <span class="dt">类型</span><span class="dv">中介机构（公司）</span><span></span>
                <span class="dt">主要联系人</span><span class="dv mono">李顾问 · 137****0031</span><span class="badge b-info">带看对接</span>
                <span class="dt">结算方式</span><span class="dv mono">半年结</span><span></span>
                <span class="dt">保护期</span><span class="dv mono">6 个月</span><span></span>
                <span class="dt">合作起始</span><span class="dv mono">2025-01-08</span><span></span>
                <span class="dt">在跟合同</span><span class="dv mono">0 份（保护期内 1）</span><span></span>
                <span class="dt">累计佣金</span><span class="dv mono">¥0.00</span><span class="badge b-gray">尚无出单</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费规则</span><span class="badge b-ok">继承全局 V3</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已切换为「自定义覆盖」（演示）：需填覆盖依据并留痕')">转为覆盖</span>
              </div>
              <div class="dl">
                <span class="dt">计费公式</span><span class="dv mono">月租金 × 月数</span><span></span>
                <span class="dt">月数</span><span class="dv mono">1.5</span><span class="badge b-gray">全局默认</span>
                <span class="dt">适用签次</span><span class="dv">仅首签</span><span></span>
                <span class="dt">续约计提</span><span class="dv mono">首签的 50%</span><span></span>
                <span class="dt">间隔判定</span><span class="dv mono">＞ 90 天 → 人工确认</span><span></span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费规则</span><span class="badge b-warn">专属（本中介独立配置）</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已打开「招商服务费规则」编辑（演示）：改动以新版本生效，历史单不回改')">编辑</span>
              </div>
              <div class="dl">
                <span class="dt">计价公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
                <span class="dt">单日租金口径</span><span class="dv">摊薄免租后</span><span></span>
                <span class="dt">面积口径</span><span class="dv mono">计租面积（㎡）</span><span></span>
                <span class="dt">默认天数</span><span class="dv mono">60 天</span><span class="badge b-warn">上限档</span>
                <span class="dt">单价系数</span><span class="dv mono">1.00</span><span></span>
                <span class="dt">天数上限</span><span class="dv mono">60 天</span><span class="badge b-warn">已达上限</span>
                <span class="dt">最近调整</span><span class="dv mono">2026-08-22（建档 60）</span><span></span>
              </div>
              <div class="warnbar">默认天数已是本中介上限；如需 90 天须走<b>政府园区引进</b>审批，并在出单时关联补充协议编号。</div>
              <div style="display:flex;gap:8px;margin-top:12px">
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已创建待生效新版本（演示）：原版本回填 effective_to，旧单不追溯')">新增版本</button>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已导出该中介规则明细（演示）')">导出明细</button>
                <span style="flex:1"></span>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已置为暂停合作（演示）：在跟合同保持不变，新合同不可再选该中介')">暂停合作</button>
              </div>
            </div>
            <div class="agt-detail" id="ad-A-042" style="display:none">
              <h3>ZZ企业服务 <span class="badge b-info" style="margin-left:6px">A-042</span> <span class="badge b-warn" style="margin-left:4px">仅服务费</span></h3>
              <div style="font-size:11.5px;color:#8a96ad;margin:2px 0 10px">最近规则调整 2026-03-11 · 由「李招商」提交 · 演示数据</div>
              <div class="dl">
                <span class="dt">类型</span><span class="dv">中介机构（公司）</span><span></span>
                <span class="dt">主要联系人</span><span class="dv mono">周经理 · 136****0042</span><span class="badge b-info">招商对接</span>
                <span class="dt">结算方式</span><span class="dv mono">季结</span><span></span>
                <span class="dt">保护期</span><span class="dv mono">12 个月</span><span></span>
                <span class="dt">合作起始</span><span class="dv mono">2022-09-01</span><span></span>
                <span class="dt">在跟合同</span><span class="dv mono">1 份（在租 1）</span><span></span>
                <span class="dt">累计佣金</span><span class="dv mono">¥96,180.00</span><span class="badge b-ok">已结清 100%</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费规则</span><span class="badge b-gray">停用（不出中介费）</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已启用中介费并继承全局 V3（演示）')">启用</span>
              </div>
              <div class="dl">
                <span class="dt">停用原因</span><span class="dv">该渠道只提供招商落地服务，不带客成交</span><span></span>
                <span class="dt">停用起始</span><span class="dv mono">2024-01-01</span><span></span>
                <span class="dt">历史单据</span><span class="dv mono">保留（2023 年及以前共 4 单）</span><span class="badge b-gray">不追溯</span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费规则</span><span class="badge b-warn">专属（本中介独立配置）</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已打开「招商服务费规则」编辑（演示）：改动以新版本生效，历史单不回改')">编辑</span>
              </div>
              <div class="dl">
                <span class="dt">计价公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
                <span class="dt">单日租金口径</span><span class="dv">摊薄免租后</span><span></span>
                <span class="dt">面积口径</span><span class="dv mono">计租面积（㎡）</span><span></span>
                <span class="dt">默认天数</span><span class="dv mono">45 天</span><span class="badge b-info">中枢档</span>
                <span class="dt">单价系数</span><span class="dv mono">0.80</span><span class="badge b-warn">低于标准</span>
                <span class="dt">天数上限</span><span class="dv mono">45 天</span><span></span>
                <span class="dt">最近调整</span><span class="dv mono">2026-03-11（系数 0.80 ← 0.90）</span><span></span>
              </div>
              <div style="display:flex;gap:8px;margin-top:12px">
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已创建待生效新版本（演示）：原版本回填 effective_to，旧单不追溯')">新增版本</button>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已导出该中介规则明细（演示）')">导出明细</button>
                <span style="flex:1"></span>
                <button class="btn btn-o btn-s" onclick="agtToast('✓ 已置为暂停合作（演示）：在跟合同保持不变，新合同不可再选该中介')">暂停合作</button>
              </div>
            </div>
            <div class="agt-detail" id="ad-none" style="display:none">
              <h3>直客（无中介） <span class="badge b-gray" style="margin-left:6px">系统内置</span></h3>
              <div style="font-size:11.5px;color:#8a96ad;margin:2px 0 10px">不可停用 · 演示数据</div>
              <div class="dl">
                <span class="dt">渠道编号</span><span class="dv mono">—（commission.agent_id 留空）</span><span></span>
                <span class="dt">在跟合同</span><span class="dv mono">3 份</span><span></span>
                <span class="dt">中介费</span><span class="dv">不出单</span><span class="badge b-gray">不适用</span>
                <span class="dt">招商服务费</span><span class="dv">可按全局档位出单（内部招商团队）</span><span></span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">中介费规则</span><span class="badge b-gray">不适用</span>
              </div>
              <div class="dl">
                <span class="dt">说明</span><span class="dv">无渠道方参与，commission 单不生成中介费明细</span><span></span>
                <span class="dt">例外</span><span class="dv">内部推荐人另走「招商服务费」科目</span><span></span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0 10px"></div>
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
                <span class="badge b-info" style="font-size:12.5px;padding:3px 10px">招商服务费规则</span><span class="badge b-ok">继承全局档位</span>
                <span class="lnk" style="margin-left:auto" onclick="agtToast('✓ 已打开直客招商服务费规则（演示）')">编辑</span>
              </div>
              <div class="dl">
                <span class="dt">计价公式</span><span class="dv mono">单日签约租金 × 面积 × 天数</span><span></span>
                <span class="dt">默认天数</span><span class="dv mono">45 天</span><span class="badge b-info">中枢档</span>
                <span class="dt">单价系数</span><span class="dv mono">1.00</span><span></span>
                <span class="dt">天数上限</span><span class="dv mono">60 天</span><span></span>
              </div>
            </div>
          </div>
        </div>
        <div class="hint">中介档案 → <span class="mono">agent</span>；中介费全局版本 → <span class="mono">agent_rule_ver</span>（唯一有效版本，个别中介可覆盖）；招商服务费天数档位 → <span class="mono">agent_svc_days</span>；出单结果 → <span class="mono">commission</span>（settle_no 主键，一单一费，基数与费率<b>写死在单上</b>）。规则变更一律「新增版本 + 回填 effective_to」，<b>不改写历史版本、不追溯已出单据</b>；保护期内的客户被其他中介重复报备时以报备时间先后判定归属。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>顶部四张 KPI 给出在册中介 / 生效规则 / 计提 / 待支付；<b>左「全局中介费规则」</b>维护<b>唯一有效版本</b>（版本历史只读，新增版本需系统管理员审批，例外中介以 chips 直接跳转其详情）；<b>右「招商服务费全局档位」</b>只给上下限与参考档位。<b>下半区</b>左侧中介列表点击任意一行 → 右侧切换该中介详情，分别展示<b>中介费规则</b>（继承全局 / 自定义覆盖，覆盖须填依据）与<b>招商服务费规则</b>（该中介专属的默认天数、单价系数、天数上限）。所有编辑均以「新增版本」方式留痕，toast 提示均标注（演示）。</p>
</section>
</template>
