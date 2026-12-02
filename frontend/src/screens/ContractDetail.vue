<template>
<section v-pre class="screen" id="sc-detail">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/contracts/202X-041</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav on"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒<span class="bdg">3</span></div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">招</span>李招商 · 招商</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>合同 202X-041 · 客户A</h1><div class="sub">3|A|1203 · 168㎡ · 押三付三 · 第 2 年起递增 5% · 模板 V1.2</div></div>
          <div class="acts">
            <span class="badge b-ok" style="padding:5px 12px">在租 leasing</span>
            <button class="btn btn-o btn-lock" onclick="editContract()" title="整本合同编辑仅「系统管理员」可操作"><span class="lk">🔒</span>编辑</button>
            <button class="btn btn-o">变更</button>
            <button class="btn btn-w">发起退租</button>
          </div>
        </div>
        <div class="tabs">
          <span class="t on" onclick="showTab(this,'dt-basic')">基本信息</span><span class="t" onclick="showTab(this,'dt-units')">房号清单</span><span class="t" onclick="showTab(this,'dt-plan')">收款计划</span><span class="t" onclick="showTab(this,'dt-records')">收款记录</span><span class="t" onclick="showTab(this,'dt-changes')">变更记录</span><span class="t" onclick="showTab(this,'dt-approvals')">审批记录</span><span class="t" onclick="showTab(this,'dt-docs')">文档</span>
        </div>

        <!-- ========== 页签 1 基本信息 ========== -->
        <div class="tabpane on" id="dt-basic">
          <div class="grid2">
            <div class="card">
              <h3>八个日期 · 独立字段</h3>
              <div class="dl">
                <span class="dt">签约日</span><span class="dv mono">2020-02-18</span><span></span>
                <span class="dt">生效日</span><span class="dv mono">2020-02-25</span><span class="badge b-ok">生效条件齐备</span>
                <span class="dt">交付日</span><span class="dv mono">2020-02-20</span><span></span>
                <span class="dt">装修期</span><span class="dv mono">02-20 ~ 03-31</span><span class="badge b-info">含在免租期内</span>
                <span class="dt">免租期</span><span class="dv mono">02-20 ~ 04-30（70 天）</span><span class="badge b-warn">免租不计租金</span>
                <span class="dt">起租日</span><span class="dv mono">2020-05-01</span><span class="badge b-info">= 免租结束次日</span>
                <span class="dt">到期日</span><span class="dv mono">2023-04-30</span><span></span>
                <span class="dt">退租交还日</span><span class="dv mono">—</span><span></span>
              </div>
              <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
              <div class="dl">
                <span class="dt">月租金</span><span class="dv mono">¥19,614.00</span><span></span>
                <span class="dt">日单价</span><span class="dv mono">¥2.50 /㎡·天</span><span></span>
                <span class="dt">物业单价</span><span class="dv mono">¥5.50 /㎡·月</span><span></span>
                <span class="dt">押金</span><span class="dv mono">押三付三 · ¥58,842.00</span><span class="badge b-ok">足额</span>
                <span class="dt">递增</span><span class="dv mono">第 2 年起 5% · 基数=上一年度租金</span><span></span>
                <span class="dt">NER</span><span class="dv mono">¥2.28 /㎡·天</span><span class="badge b-ok">让利 0%</span>
              </div>
            </div>
            <div class="card">
              <h3>关联与快照</h3>
              <div class="dl">
                <span class="dt">承租方</span><span class="dv">客户A <span class="mono" style="color:#8a96ad">T-000001</span></span><span class="badge b-ok">准入通过</span>
                <span class="dt">签约主体</span><span class="dv">出租方主体</span><span class="badge b-ok">有效</span>
                <span class="dt">成交渠道</span><span class="dv">中介A <span class="mono" style="color:#8a96ad">A-023 · 中介</span></span><span class="badge b-info">保护期 6 个月</span>
                <span class="dt">主要联系人</span><span class="dv">李经理（财务）138****0000</span><span class="badge b-info">默认</span>
                <span class="dt">是否开票</span><span class="dv mono">是 · 增值税专用发票</span><span class="badge b-info">抬头 = 承租方</span>
                <span class="dt">税率快照</span><span class="dv mono">9%（一般计税 · 签约日版本）</span><span class="badge b-info">不追溯</span>
                <span class="dt">收款账号快照</span><span class="dv mono">银行尾号 …9557</span><span class="badge b-info">默认户</span>
                <span class="dt">签署方式 / 状态</span><span class="dv mono">paper / sealed</span><span class="badge b-info">电子签预埋</span>
                <span class="dt">法定送达地址</span><span class="dv">××路 88 号 1203 室</span><span></span>
                <span class="dt">备案号 / 续租通知</span><span class="dv mono">沪房租备 2020-1183 / 提前 60 天</span><span></span>
                <span class="dt">风险等级 / 退租复原</span><span class="dv">B / 按附件</span><span></span>
              </div>
            </div>
          </div>
          <div class="hint">金额类字段只读展示<b>首记录在案</b>口径；合同与公司主体 / 税率 / 收款账户之间为快照引用，主数据调整不追溯历史账单；八个日期全部独立成字段，禁止文本混装。</div>
        </div>

        <!-- ========== 页签 2 房号清单 ========== -->
        <div class="tabpane" id="dt-units">
          <div class="card t">
            <table class="tb">
              <thead><tr><th>房号</th><th>楼栋</th><th>幢</th><th>楼层</th><th class="num">计租面积</th><th>面积口径</th><th>主房号</th><th>起租日</th><th>退租日</th><th>拆分自</th><th>状态</th></tr></thead>
              <tbody>
                <tr><td class="mono">3|A|1203</td><td>3 号楼</td><td>A</td><td>十二层</td><td class="num">168.00</td><td>建筑面积</td><td><span class="badge b-ok">是</span></td><td class="mono">2020-05-01</td><td class="mono">—</td><td class="mono">—</td><td><span class="badge b-ok">在租</span></td></tr>
                <tr style="color:#8a96ad"><td class="mono">3|A|1204</td><td>3 号楼</td><td>A</td><td>十二层</td><td class="num">80.00</td><td>建筑面积</td><td>—</td><td class="mono">2021-06-01</td><td class="mono">2022-02-28</td><td class="mono">—</td><td><span class="badge b-gray">已退（CH-202X-002）</span></td></tr>
              </tbody>
            </table>
            <div style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700"><span style="flex:1">当前计租面积合计</span><span class="mono">168.00 ㎡</span></div>
          </div>
          <div class="grid2" style="margin-top:14px">
            <div class="card-in"><h4>追加式维护（append-only）</h4><span style="font-size:12.5px;color:#5b6673">扩租 = 新增行（如 2021-06 的 1204），退租 = 回填该行退租日，<b>不改写原行、不物理删除</b>；合同总面积 = 各行当前生效面积之和；一间房一行，与 unit.unit_id 严格一致。</span></div>
            <div class="card-in"><h4>拆分血缘</h4><span style="font-size:12.5px;color:#5b6673">本合同房号无拆分记录。拆分示例（真实数据）：A 幢二层 <b>209 → 2091 / 2092 / 2093</b>，子房间面积合计 = 父房间，血缘写 <span class="mono">contract_unit.split_from</span>；在租 / 退租中房间禁止拆分合并。</span></div>
          </div>
          <div class="hint">交互：行内「编辑」仅改起租 / 退租日与主房号标记；新增房号须先在出租矩阵确认空置；跨幢房号须同属一个签约主体（账户归属校验）。</div>
        </div>

        <!-- ========== 页签 3 收款计划 ========== -->
        <div class="tabpane" id="dt-plan">
          <div class="card t">
            <table class="tb">
              <thead><tr><th>期数</th><th>期间</th><th>起止</th><th>应付日</th><th class="num">应收</th><th>税率</th><th>收款账户</th><th>状态</th><th>操作</th></tr></thead>
              <tbody>
                <tr><td>1</td><td class="mono">2024Y1</td><td class="mono">2024-05-01 ~ 07-31</td><td class="mono">05-05</td><td class="num">¥58,842.00</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>2</td><td class="mono">2024Y2</td><td class="mono">2024-08-01 ~ 10-31</td><td class="mono">08-05</td><td class="num">¥58,842.00</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>3</td><td class="mono">2024Y3</td><td class="mono">2024-11-01 ~ 2021-01-31</td><td class="mono">11-05</td><td class="num">¥58,842.00</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>4</td><td class="mono">2024Y4</td><td class="mono">2025-02-01 ~ 04-30</td><td class="mono">02-05</td><td class="num">¥58,842.00</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>5</td><td class="mono">2025Y1</td><td class="mono">2025-05-01 ~ 07-31</td><td class="mono">05-05</td><td class="num">¥61,784.10</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>6</td><td class="mono">2025Y2</td><td class="mono">2025-08-01 ~ 10-31</td><td class="mono">08-05</td><td class="num">¥61,784.10</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>7</td><td class="mono">2025Y3</td><td class="mono">2025-11-01 ~ 2022-01-31</td><td class="mono">11-05</td><td class="num">¥61,784.10</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>8</td><td class="mono">2025Y4</td><td class="mono">2026-02-01 ~ 04-30</td><td class="mono">02-05</td><td class="num">¥61,784.10</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>9</td><td class="mono">2026Y1</td><td class="mono">2026-05-01 ~ 07-31</td><td class="mono">05-05</td><td class="num">¥64,873.32</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-ok">已核销</span></td><td class="op"><span style="color:#c3cede;font-size:11px">已锁定</span></td></tr>
                <tr><td>10</td><td class="mono">2026Y2</td><td class="mono">2026-08-01 ~ 10-31</td><td class="mono">08-05</td><td class="num">¥64,873.32</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-bad">逾期 165 天</span></td><td class="op"><span class="lnk" onclick="openPlan(10)">编辑</span></td></tr>
                <tr><td>11</td><td class="mono">2026Y3</td><td class="mono">2026-11-01 ~ 2023-01-31</td><td class="mono">11-05</td><td class="num">¥64,873.32</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-bad">逾期 79 天</span></td><td class="op"><span class="lnk" onclick="openPlan(11)">编辑</span></td></tr>
                <tr><td>12</td><td class="mono">2026Y4</td><td class="mono">2027-02-01 ~ 04-30</td><td class="mono">02-05</td><td class="num">¥64,873.32</td><td class="mono">9%</td><td class="mono">…****</td><td><span class="badge b-info">未到期</span></td><td class="op"><span class="lnk" onclick="openPlan(12)">编辑</span></td></tr>
              </tbody>
            </table>
            <div style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700">
              <span style="flex:1">合计（12 期 · 押三付三 · 首期 period_from = rent_start）</span><span class="mono">¥741,997.68</span>
            </div>
          </div>
          <div class="grid3" style="margin-top:14px">
            <div class="card-in"><h4>分年小计</h4><div style="font-size:12.5px;line-height:2">第 1 年 ¥235,368.00<br>第 2 年 ¥247,136.40（递增 +5%）<br>第 3 年 ¥259,493.28（递增 +5%）</div></div>
            <div class="card-in"><h4>校验</h4><div class="okbar" style="margin:0">✓ 计划合计 = 合同总额</div><div style="font-size:12px;color:#5b6673;margin-top:8px">已收 9/12 期 · 未收 ¥194,619.96（期 10–12）；免租期 70 天不出账单</div></div>
            <div class="card-in"><h4>会计口径</h4><div style="font-size:12.5px;line-height:2">直线法月均确认 <b class="mono">¥20,610.49</b><br>税法按应付日确认<br>暂时性差异以本台账支撑</div></div>
          </div>
          <div class="hint">交互：「重新生成」仅在合同金额 / 日期变更后可用（合计校验不过即 422 阻断）；已出账单的账号 / 税率快照不回改；期数行点击进收款记录并定位该期核销流水。</div>
        </div>

        <!-- ========== 页签 4 收款记录 ========== -->
        <div class="tabpane" id="dt-records">
          <div class="filters">
            <span class="chip on">全部</span><span class="chip">房租</span><span class="chip">押金</span><span class="chip">物业</span>
            <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 14 笔 ｜ 已收合计 ¥550,586.40（含押金在账 ¥58,842.00）</span>
          </div>
          <div class="card t">
            <table class="tb">
              <thead><tr><th>日期</th><th>内容</th><th>科目</th><th class="num">已收</th><th>方式</th><th>凭证号</th><th>核销人</th><th>状态</th></tr></thead>
              <tbody>
                <tr><td class="mono">2024-02-25</td><td>押金到账（押三）</td><td>押金</td><td class="num">¥58,842.00</td><td>银行转账</td><td class="mono">TF-20240225-011</td><td>张财务</td><td><span class="badge b-info">在账</span></td></tr>
                <tr><td class="mono">2024-05-06</td><td>第 1 期租金</td><td>房租</td><td class="num">¥58,842.00</td><td>银行转账</td><td class="mono">TF-20240506-008</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2024-08-06</td><td>第 2 期租金</td><td>房租</td><td class="num">¥58,842.00</td><td>银行转账</td><td class="mono">TF-20240806-003</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2024-11-05</td><td>第 3 期租金</td><td>房租</td><td class="num">¥58,842.00</td><td>银行转账</td><td class="mono">TF-20241105-019</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2025-02-04</td><td>第 4 期租金</td><td>房租</td><td class="num">¥58,842.00</td><td>银行转账</td><td class="mono">TF-20250204-006</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2025-05-06</td><td>第 5 期租金（递增后）</td><td>房租</td><td class="num">¥61,784.10</td><td>银行转账</td><td class="mono">TF-20250506-012</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2025-09-02</td><td>2021Q3 物业费</td><td>物业费</td><td class="num">¥9,240.00</td><td>银行转账</td><td class="mono">TF-20250902-021</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2026-05-06</td><td>第 9 期租金（递增后）</td><td>房租</td><td class="num">¥64,873.32</td><td>银行转账</td><td class="mono">TF-20260506-009</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
                <tr><td class="mono">2027-04-06</td><td>第 12 期租金（末期）</td><td>房租</td><td class="num">¥64,873.32</td><td>银行转账</td><td class="mono">TF-20270406-014</td><td>张财务</td><td><span class="badge b-ok">已核销</span></td></tr>
              </tbody>
            </table>
            <div style="display:flex;padding:9px 10px;border-top:1px solid var(--line);background:#f7f9fc;font-size:12px;font-weight:700"><span style="flex:1">合计（本页 9 笔 / 全量 14 笔 · 已核销期 1–9）</span><span class="mono" style="color:var(--ok)">¥550,586.40</span></div>
          </div>
          <div class="hint">交互：核销动作在收款台账屏完成并回写本列表；「在账」押金不计入已收租金，退租结算时抵扣或退还；导出与源《台账.xlsx》同口径（应收 / 已收 / 未收三列）。</div>
        </div>

        <!-- ========== 页签 5 变更记录 ========== -->
        <div class="tabpane" id="dt-changes">
          <div class="card t">
            <table class="tb">
              <thead><tr><th>编号</th><th>类型</th><th>变更内容</th><th>原值</th><th>新值</th><th>生效日</th><th>审批人</th><th>依据</th><th>状态</th></tr></thead>
              <tbody>
                <tr><td class="mono">CH-202X-008</td><td>面积</td><td>扩租新增房号 3|A|1204</td><td class="mono">—</td><td class="mono">80.00 ㎡</td><td class="mono">2021-06-01</td><td>招商负责人</td><td class="mono">补充协议 2021-B-008</td><td><span class="badge b-ok">已生效</span></td></tr>
                <tr><td class="mono">CH-202X-002</td><td>面积</td><td>退租房号 3|A|1204</td><td class="mono">80.00 ㎡</td><td class="mono">—</td><td class="mono">2022-03-01</td><td>招商负责人</td><td class="mono">退租确认书 TZ-202X-003</td><td><span class="badge b-ok">已生效</span></td></tr>
                <tr><td class="mono">CH-202X-009</td><td>租金</td><td>阶段性降租 2.5%（12 个月）</td><td class="mono">¥21,624.44</td><td class="mono">¥21,083.83</td><td class="mono">2022-11-01</td><td>总经理</td><td class="mono">补充协议 2022-B-021</td><td><span class="badge b-ok">已生效</span></td></tr>
                <tr><td class="mono">CH-202X-001</td><td>用途</td><td>办公 → 办公 + 展示</td><td class="mono">办公</td><td class="mono">办公+展示</td><td class="mono">2026-03-01</td><td>—</td><td>—</td><td><span class="badge b-warn">草稿 · 待审批</span></td></tr>
              </tbody>
            </table>
          </div>
          <div class="grid2" style="margin-top:14px">
            <div class="card-in"><h4>生效规则</h4><span style="font-size:12.5px;color:#5b6673">变更单 <b>无补充协议编号不得生效</b>；生效日须与收款计划衔接（已出账单不回改，差额进下期或新变更单）；before_after 精确到字段，审计可逐项回溯。</span></div>
            <div class="card-in"><h4>P5 审批流</h4><span style="font-size:12.5px;color:#5b6673">按金额与偏离级别分级：轻度（招商经理）→ 中度（运营负责人）→ 重度（项目负责人 + 财务复核）→ 特批（总经理 + 法务）；本期 P1 由系统管理员代审批并留痕。</span></div>
          </div>
          <div class="hint">交互：「新建变更」仅对 leasing / amended / expired 开放；草稿可编辑 / 作废；已生效变更只读，修正须新开变更单。</div>
        </div>

        <!-- ========== 页签 6 审批记录 ========== -->
        <div class="tabpane" id="dt-approvals">
          <div class="grid2o">
            <div class="card">
              <h3>流程时间线 <span style="font-size:11px;color:#8a96ad;font-weight:400">（audit_log · 只增不改）</span></h3>
              <div class="tl">
                <div class="it blue"><div class="t">2020-02-20 14:02 · 招商</div>提交审批：合同 202X-041 用印与生效条件</div>
                <div class="it green"><div class="t">2020-02-21 09:15 · 系统管理员</div>审批通过 · 同意：首期款已到账、证照齐全</div>
                <div class="it"><div class="t">2020-02-21 09:16 · 系统管理员</div>备注：中介费 1.5 个月已登记，佣金台账可查</div>
                <div class="it blue"><div class="t">2021-05-28 10:40 · 招商</div>变更审批：CH-202X-008 扩租 1204</div>
                <div class="it green"><div class="t">2021-05-29 15:02 · 系统管理员</div>审批通过 · 同意：补充协议已归档</div>
              </div>
            </div>
            <div class="card">
              <h3>待办审批 <span class="badge b-warn" style="margin-left:6px">1 条</span></h3>
              <div style="font-size:12.5px;line-height:1.9;color:#5b6673">
                <b>CH-202X-001 用途变更</b>（草稿）<br>提交人：李招商 · 2026-10-18 16:20<br>变更：办公 → 办公 + 展示 · 生效 2026-03-01<br><span class="badge b-warn">缺补充协议编号</span>
              </div>
              <div class="fld" style="margin:10px 0"><label>审批意见</label><div class="v" style="color:#8a96ad">请补充用途变更对消防 / 物业的影响说明…</div></div>
              <div style="display:flex;gap:8px">
                <button class="btn btn-g">同意（系统管理员代审批）</button>
                <button class="btn btn-o">驳回</button>
              </div>
              <div style="font-size:11.5px;color:#8a96ad;margin-top:10px">P1 仅系统管理员可执行；动作落 audit_log（操作人 / 时间 / 前后值 / 意见），不可物理删除。</div>
            </div>
          </div>
          <div class="hint">交互：筛选 chips（全部 / 待办 / 已办 / 我的）；同意 / 驳回后时间线即时追加一条并推送消息中心；越权账号看不到执行按钮（服务端 403 + 留痕）。</div>
        </div>

        <!-- ========== 页签 7 文档 ========== -->
        <div class="tabpane" id="dt-docs">
          <div class="card t">
            <table class="tb">
              <thead><tr><th>文档编号</th><th>名称</th><th>类型</th><th>版本</th><th>大小</th><th>上传人</th><th>上传日期</th><th>SHA-256</th><th>操作</th></tr></thead>
              <tbody>
                <tr><td class="mono">D-202X-041-01</td><td>房屋租赁合同（签署版）.pdf</td><td>主合同</td><td><span class="badge b-ok">签署版</span></td><td class="mono">2.1 MB</td><td>王××</td><td class="mono">2020-02-21</td><td class="mono" style="color:#8a96ad">a3f1…9c2d</td><td class="lnk">下载 ｜ 预览</td></tr>
                <tr><td class="mono">D-202X-041-02</td><td>交付验收单.pdf</td><td>验收单</td><td>V1</td><td class="mono">480 KB</td><td>周物业</td><td class="mono">2020-02-20</td><td class="mono" style="color:#8a96ad">7b2e…1a04</td><td class="lnk">下载 ｜ 预览</td></tr>
                <tr><td class="mono">D-202X-041-03</td><td>补充协议 2021-B-008（扩租）.pdf</td><td>补充协议</td><td><span class="badge b-ok">签署版</span></td><td class="mono">1.2 MB</td><td>王××</td><td class="mono">2021-05-28</td><td class="mono" style="color:#8a96ad">5c8d…e771</td><td class="lnk">下载 ｜ 预览</td></tr>
                <tr><td class="mono">D-202X-041-04</td><td>退租确认书 TZ-202X-003.pdf</td><td>结算单</td><td><span class="badge b-ok">签署版</span></td><td class="mono">620 KB</td><td>王××</td><td class="mono">2022-03-02</td><td class="mono" style="color:#8a96ad">9e4f…02b8</td><td class="lnk">下载 ｜ 预览</td></tr>
                <tr><td class="mono">D-202X-041-05</td><td>收款账户确认单.pdf</td><td>函件</td><td>V1</td><td class="mono">210 KB</td><td>张财务</td><td class="mono">2026-01-15</td><td class="mono" style="color:#8a96ad">1d6a…77c3</td><td class="lnk">下载 ｜ 预览</td></tr>
              </tbody>
            </table>
          </div>
          <div class="grid2" style="margin-top:14px">
            <div class="card-in"><h4>存证与版本</h4><span style="font-size:12.5px;color:#5b6673">上传即算 SHA-256 留证；「签署版」唯一且不可覆盖；旧版转历史（V1 / V2…），谈判始终用最新版；主合同缺失时合同不允许进入 signed。</span></div>
            <div class="card-in"><h4>归档口径</h4><span style="font-size:12.5px;color:#5b6673">一合同一卷组卷；保存年限 <b>10 年</b>（到期只转封存、不删除不下线）；涉诉文档单独延长；档案位置 <span class="mono">archive_box</span> 可检索。</span></div>
          </div>
          <div class="hint">交互：「上传」按 doc_type 归类并强制版本号；下载走带签名的临时链接（留痕）；电子签启用后签署件由 ISignProvider 回填 cert 与哈希，表结构不变。</div>
        </div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>七个页签全部可切换（基本信息 / 房号清单 / 收款计划 / 收款记录 / 变更记录 / 审批记录 / 文档），路由 <span class="mono">#/contracts/202X-041?tab=plan</span> 支持深链；「变更」仅对 leasing / amended / expired 开放且必须关联补充协议编号；「发起退租」进入三场景选择；审批记录页签供系统管理员执行代审批动作。</p>
</section>
</template>
