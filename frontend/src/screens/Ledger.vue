<template>
<section v-pre class="screen" id="sc-ledger">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/ledger</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav on"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒<span class="bdg">3</span></div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">财</span>张财务 · 财务</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>收款台账与对账</h1><div class="sub">全户流水 · 应收 / 已收 / 未收三口径 · 与源表逐分核对</div></div>
          <div class="acts">
            <button class="btn btn-o" onclick="openImport()">导入收款记录</button>
            <button class="btn btn-p" onclick="openPay()">＋ 登记收款</button>
            <button class="btn btn-o">导出 Excel</button>
            <button class="btn btn-p" onclick="openRecon()">月度对账</button>
            <button class="btn btn-o btn-lock" id="erpBtn" onclick="openErp()" title="需「系统管理员」权限"><span class="lk">🔒</span>财务系统对接</button>
          </div>
        </div>
        <div class="kpis">
          <div class="kpi"><div class="k">应收合计</div><div class="v" style="color:var(--brand-dk)">¥25,756,082.30</div></div>
          <div class="kpi"><div class="k">已收合计</div><div class="v" style="color:var(--ok)">¥24,860,244.85</div></div>
          <div class="kpi"><div class="k">未收合计</div><div class="v" style="color:var(--bad)">¥895,837.45</div></div>
          <div class="kpi"><div class="k">未收占比</div><div class="v" style="color:var(--warn)">3.5%</div></div>
        </div>
        <div class="filters">
          <select class="sel" id="fYear" onchange="ledgerFilter()"><option>年度：2026</option><option>年度：2025</option><option>年度：2024</option></select>
          <select class="sel" id="fMonth" onchange="ledgerFilter()"><option>月份：全年</option><option>月份：01 月</option><option>月份：02 月</option><option>月份：03 月</option><option>月份：04 月</option><option>月份：05 月</option><option>月份：06 月</option><option>月份：07 月</option><option>月份：08 月</option><option>月份：09 月</option><option selected="">月份：10 月</option><option>月份：11 月</option><option>月份：12 月</option></select>
          <span class="qchips" id="qChips">
            <span class="chip" data-q="m">本月</span><span class="chip" data-q="q">本季</span><span class="chip on" data-q="y">全年</span>
          </span>
          <select class="sel" onchange="ledgerFilter()"><option>科目：全部 ▾</option><option>房租</option><option>物业费</option><option>押金</option><option>风口费</option><option>税金</option></select>
          <select class="sel" onchange="ledgerFilter()"><option>楼栋：全部 ▾</option></select>
          <select class="sel" onchange="ledgerFilter()"><option>状态：全部 ▾</option><option>逾期</option><option>部分核销</option><option>已核销</option></select>
          <input class="inp" style="width:150px" placeholder="搜索承租人 / 内容…">
        </div>
        <div class="card t">
          <table class="tb">
            <thead><tr><th>承租人</th><th>日期</th><th>内容</th><th>科目</th><th class="num">应收</th><th class="num">已收</th><th class="num">未收</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr><td>客户A</td><td class="mono">2026-10-05</td><td>第 3 期租金</td><td>房租</td><td class="num">¥19,614.00</td><td class="num">¥19,614.00</td><td class="num">¥0.00</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span class="lnk" onclick="openPay(0)">核销</span><span class="lnk" onclick="openPay(0,1)">编辑</span></td></tr>
              <tr><td>客户B</td><td class="mono">2026-10-08</td><td>2026Q4 物业费</td><td>物业费</td><td class="num">¥15,360.00</td><td class="num">¥10,000.00</td><td class="num">¥5,360.00</td><td><span class="badge b-warn">部分核销</span></td><td class="op"><span class="lnk" onclick="openPay(1)">核销</span><span class="lnk" onclick="openPay(1,1)">编辑</span></td></tr>
              <tr><td>客户C</td><td class="mono">2026-09-30</td><td>第 2 期租金</td><td>房租</td><td class="num">¥15,200.00</td><td class="num">¥0.00</td><td class="num" style="color:var(--bad);font-weight:700">¥15,200.00</td><td><span class="badge b-bad">逾期 22 天</span></td><td class="op"><span class="lnk" onclick="openPay(2)">核销</span><span class="lnk" onclick="openPay(2,1)">编辑</span></td></tr>
              <tr><td>苏州UU设计</td><td class="mono">2026-10-01</td><td>风口费</td><td>风口费</td><td class="num">¥3,000.00</td><td class="num">¥3,000.00</td><td class="num">¥0.00</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span class="lnk" onclick="openPay(3)">核销</span><span class="lnk" onclick="openPay(3,1)">编辑</span></td></tr>
              <tr><td>南京VV实业</td><td class="mono">2026-08-20</td><td>税金（代扣）</td><td>税金</td><td class="num">¥892.50</td><td class="num">¥0.00</td><td class="num" style="color:var(--bad);font-weight:700">¥892.50</td><td><span class="badge b-bad">逾期 63 天</span></td><td class="op"><span class="lnk" onclick="openPay(4)">核销</span><span class="lnk" onclick="openPay(4,1)">编辑</span></td></tr>
            </tbody>
          </table>
          <div style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700">
            <span style="flex:1">总计（本页 6 行 / 全量 2,701 行）</span>
            <span class="num mono" style="width:110px">¥68,666.50</span>
            <span class="num mono" style="width:110px;color:var(--ok)">¥46,214.00</span>
            <span class="num mono" style="width:110px;color:var(--bad)">¥22,452.50</span>
            <span class="badge b-info">实时</span>
          </div>
          <div style="padding:7px 10px;border-top:1px solid var(--line);background:#fff;font-size:11px;color:#8a96ad" id="ledgerFilterTip">当前筛选：2026 年 · 10 月 · 全部科目 · 全部楼栋 · 全部状态 ｜ 命中 2,701 行中的 386 行（演示）</div>
        </div>
        <div class="card" style="margin-top:14px">
          <div style="display:flex;align-items:center;flex-wrap:wrap;gap:10px">
            <h3 style="margin:0">月度对账 · 2026-09</h3>
            <span class="badge b-warn">不平 · 待确认差异 ¥62,833.29</span>
            <span style="font-size:11.5px;color:#8a96ad">系统 208 笔 ↔ 源表 195 笔 · 自动匹配 191 笔 · 差异 4 项</span>
            <button class="btn btn-p btn-s" style="margin-left:auto" onclick="openRecon()">进入对账台 →</button>
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:10px">
            <span class="okbar">✓ 应收 ¥1,038,224.17 与源表逐分一致</span>
            <span class="warnbar">⚠ 晶柏 ¥60,444.00 科目不符（源表记「收款」未拆分）</span>
            <span class="warnbar">⚠ 拾禾 ¥10.71 手续费尾差</span>
            <span class="warnbar">⚠ 无名款 ¥8,600.00 待认领</span>
          </div>
          <div style="font-size:12px;color:#5b6673;margin-top:8px">差异未确认时月报不允许签收；确认动作留痕（操作人 / 时间 / 意见）。</div>
        </div>
        <div class="card" style="margin-top:14px">
          <h3>账龄分层（未收 ¥895,837.45）</h3>
          <div style="display:flex;height:26px;border-radius:7px;overflow:hidden;font-size:10.5px;color:#fff;font-weight:600;margin-bottom:10px">
            <div style="width:46%;background:#12a150;display:flex;align-items:center;justify-content:center">30 天内 46%</div>
            <div style="width:31%;background:#b7791f;display:flex;align-items:center;justify-content:center">30–60 天 31%</div>
            <div style="width:12%;background:#d64545;display:flex;align-items:center;justify-content:center">60–90 天 12%</div>
            <div style="width:11%;background:#8b1f1f;display:flex;align-items:center;justify-content:center">90 天+ 11%</div>
          </div>
          <div class="grid2">
            <table class="tb">
              <thead><tr><th>账龄</th><th class="num">未收金额</th><th class="num">占比</th><th>催收阶段</th><th>动作</th></tr></thead>
              <tbody>
                <tr><td>30 天内</td><td class="num">¥412,085.23</td><td class="num">46%</td><td><span class="badge b-info">M0 提醒</span></td><td class="lnk">短信 / 电话</td></tr>
                <tr><td>30–60 天</td><td class="num">¥277,709.61</td><td class="num">31%</td><td><span class="badge b-warn">M1 催告</span></td><td class="lnk">发催告函</td></tr>
                <tr><td>60–90 天</td><td class="num">¥107,500.49</td><td class="num">12%</td><td><span class="badge b-bad">M2 约谈</span></td><td class="lnk">还款计划</td></tr>
                <tr><td>90 天以上</td><td class="num">¥98,542.12</td><td class="num">11%</td><td><span class="badge b-bad">M3 法律</span></td><td class="lnk">诉讼准备</td></tr>
              </tbody>
            </table>
            <div class="card-in">
              <h4>口径</h4>
              <div style="font-size:12.5px;color:#5b6673;line-height:1.9">
                账龄按 <span class="mono">due_date + grace_days</span> 起算；<br>
                逾期第 1 / 15 / 30 日触发提醒（M0–M3）；<br>
                违约清退走「催告 → 解除 → 诉讼 → 执行」，<br>
                <b>严禁断水断电 / 换锁 / 留置财物</b>；<br>
                欠租率 = 逾期应收 ÷ 当期应收，＞5% 专项处理。
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>时间维度支持<b>年度 + 月份</b>筛选（另有本月 / 本季 / 全年快捷）；「＋ 登记收款」选合同 → 勾选待核销账单 → 填收款信息 → 金额按到期日自动分配预览 → 保存即时更新已收 / 未收并重算账龄；行内「核销 / 编辑」可对单笔操作（编辑仅改收款信息，账单金额变更须红冲留痕）；「导入收款记录」走「选文件 → 字段映射 → 校验预览 → 入库为待核销到账」（不直接核销，进对账台勾兑，批次可整批撤销）；「财务系统对接」（位于「月度对账」右侧，🔒 <b>仅系统管理员</b>可进入——当前财务角色点击按钮提示无权限，越权调用由服务端 403 拦截）为接口预留配置（收款单推送 / 流水拉取 / 科目映射 / 差异回传，未启用）；「月度对账」进入对账台做逐笔勾兑与月报签收；「导出」与源《台账.xlsx》同口径。</p>
</section>
</template>
