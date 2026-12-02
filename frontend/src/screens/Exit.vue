<template>
<section v-pre class="screen" id="sc-exit">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/exit/EX-202X-012</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav on"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒</div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">招</span>李招商 · 招商</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>退租管理</h1><div class="sub">进行中 3 张（提前退租 1 · 到期退租 1 · 违约清退 1）｜ 本年累计退租 14 单 · 退租面积 1,842 ㎡ ｜ 下方切换场景查看各自处理界面</div></div>
          <div class="acts"><button class="btn btn-p" onclick="exitToast('✓ 已打开发起退租（演示）：选合同 → 选场景 → 系统自动校验可退状态与 prev_lc')">＋ 发起退租</button></div>
        </div>
        <div class="chiprow" id="exitChips" style="margin-bottom:14px">
          <span class="chip" data-scene="提前退租" onclick="exitScene('提前退租')">提前退租　EX-202X-012</span>
          <span class="chip" data-scene="到期退租" onclick="exitScene('到期退租')">到期退租　EX-202X-009</span>
          <span class="chip on" data-scene="违约清退" onclick="exitScene('违约清退')">违约清退　EX-202X-014</span>
          <span style="font-size:11.5px;color:#8a96ad;margin-left:6px;align-self:center" id="exitTip">正在办理：违约清退 · 第 8 / 8 步「归档释放」（点击页头 chips 可切换其他退租单）</span>
        </div>
        <div id="exitPanes">
        <div class="exit-pane" data-scene="提前退租">
          <div style="display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:12px">
            <div>
              <div style="font-size:15px;font-weight:700">退租单 EX-202X-012 · 合同 202X-041 客户A <span class="badge b-warn" style="margin-left:6px">提前退租</span> <span class="badge b-info" style="margin-left:4px">退租中</span></div>
              <div style="font-size:11.5px;color:#8a96ad;margin-top:3px">房源 3|A|1203 · 168 ㎡ ｜ 期望交还日 2026-11-10 ｜ 发起人 李招商（招商） ｜ 状态流转 leasing → vacating（prev_lc = leasing）</div>
            </div>
            <div style="margin-left:auto;display:inline-flex;gap:8px">
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成退租单 PDF（演示）：含八步附件清单与哈希')">导出退租单</button>
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 取消退租须填原因，lc 回退至 leasing（演示）')">取消退租</button>
            </div>
          </div>
          <div class="warnbar">提前退租：承租人主动申请提前终止；须校验<b>提前通知期</b>（合同约定 60 天）与是否已签终止协议；违约金按 3 个月租金计提，免租按未履行比例追回。</div>
        <div class="steps" id="steps-early">
            <div class="st done pick" onclick="exitStep('early',1)" style="border-color: transparent;"><span class="c">1</span><div>受理立案</div></div>
            <div class="st done pick" onclick="exitStep('early',2)" style="border-color: transparent;"><span class="c">2</span><div>费用测算</div></div>
            <div class="st done pick" onclick="exitStep('early',3)" style="border-color: transparent;"><span class="c">3</span><div>协商签署</div></div>
            <div class="st done pick" onclick="exitStep('early',4)" style="border-color: transparent;"><span class="c">4</span><div>现场验收</div></div>
            <div class="st cur pick sel" onclick="exitStep('early',5)" style="border-color: transparent;"><span class="c">5</span><div>费用结清</div></div>
            <div class="st pick" onclick="exitStep('early',6)" style="border-color: transparent;"><span class="c">6</span><div>押金处理</div></div>
            <div class="st pick" onclick="exitStep('early',7)" style="border-color: transparent;"><span class="c">7</span><div>房屋交还</div></div>
            <div class="st pick" onclick="exitStep('early',8)" style="border-color: transparent;"><span class="c">8</span><div>归档释放</div></div>
          </div>
      <div class="stp-wrap" id="stp-early">
        <div class="stp-note">👇 点击上方步骤条（或下方「八步清单」任一行）查看该步骤的完整办理界面；已完成步骤<b>只读</b>（仅可回退，须审批），八步<b>不可跳过</b>，未开始步骤的操作按钮一律置灰。</div>
      <div class="stp-pane" data-step="1" id="stp-early-1">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 1 步 · 受理立案 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：退租申请单；确认合同生命周期可退、无进行中变更 ｜ 完成时间：2026-10-08 09:20 ｜ 附件：退租申请单（盖章扫描）</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 1 步「受理立案」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 1 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>退租申请 · 受理登记</h3>
      <div class="dl">
        <span class="dt">退租单号</span><span class="dv mono">EX-202X-012</span>
        <span class="dt">关联合同</span><span class="dv mono">202X-041</span><span class="badge b-gray">已签署并生效</span>
        <span class="dt">承租人</span><span class="dv mono">客户A（T-000001）</span><span class="badge b-info">B 级</span>
        <span class="dt">房源 / 面积</span><span class="dv mono">3|A|1203 · 168 ㎡</span>
        <span class="dt">申请渠道</span><span class="dv mono">承租人书面申请（盖章）</span><span class="badge b-warn">承租人发起</span>
        <span class="dt">申请人 / 联系电话</span><span class="dv mono">李招商（招商）/ 138****0000</span>
        <span class="dt">退租原因</span><span class="dv mono">经营调整，提前迁出</span>
        <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-10-08 / 2026-11-10</span><span class="badge b-info">提前 33 天</span>
        <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2027-05-31 / 6.7 个月</span>
        <span class="dt">备注</span><span class="dv mono">客户同意按约定计提 3 个月租金违约金并放弃恢复免租抗辩。</span>
      </div>
      
      </div>
      <div class="card">
        <h3>立案校验（闸门一）</h3>
      <div class="ckr"><span>合同生命周期可退</span><span class="mono" style="color:#5b6673">leasing → vacating</span><span class="badge b-ok">允许</span></div>
      <div class="ckr"><span>无进行中变更单</span><span class="mono" style="color:#5b6673">无在办变更（变更单 CHG-202X-021 已作废）</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>无重复在办退租单</span><span class="mono" style="color:#5b6673">按 202X-041 幂等校验</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>房源可释放校验</span><span class="mono" style="color:#5b6673">1203 无在办预订 / 拆分</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>提前通知期</span><span class="mono" style="color:#5b6673">提前 33 天（合同要求 60 天，已签补充协议豁免）</span><span class="badge b-warn">已豁免</span></div>
      <div class="ckr"><span>prev_lc 留存</span><span class="mono" style="color:#5b6673">prev_lc = leasing</span><span class="badge b-ok">已留存</span></div>
      <div class="ckr"><span>发起主体校验</span><span class="mono" style="color:#5b6673">承租方书面申请与签约主体一致</span><span class="badge b-ok">通过</span></div>
      <div class="okbar">✓ 已于 <b>2026-10-08 09:20</b> 立案：生命周期 leasing → <b>vacating</b>，prev_lc = leasing 已留存，写入 audit_log。</div>
      <div class="stp-note">立案后：lc 由 <b>leasing</b> 转 <b>vacating</b>，prev_lc 留存用于取消退租时回退；房源仍计「已租」面积，禁止直接投放。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="2" id="stp-early-2">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 2 步 · 费用测算 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算测算表（欠费 / 违约金 / 追回 / 占用费） ｜ 完成时间：2026-10-12 14:05 ｜ 附件：结算测算表 v1</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 2 步「费用测算」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 2 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用测算 · 参数与明细</h3>
      <div class="dl">
        <span class="dt">结算基准日</span><span class="dv mono">2026-11-10（期望交还日）</span>
        <span class="dt">合同月租金</span><span class="dv mono">¥19,614.00</span>
        <span class="dt">成交单价</span><span class="dv mono">¥3.84 / ㎡ / 天</span>
        <span class="dt">押金</span><span class="dv mono">58,842.00（押三）</span>
        <span class="dt">已享免租</span><span class="dv mono">60 天（已履行 19 天）</span>
        <span class="dt">剩余租期</span><span class="dv mono">6.7 个月</span>
        <span class="dt">违约金口径</span><span class="dv mono">提前退租违约金 3 个月租金（合同第 12.3 条）</span>
        <span class="dt">免租追回口径</span><span class="dv mono">免租按未履行比例追回（补充协议系数 68%）</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th></tr></thead>
      <tbody>
      <tr><td>欠租（截至交还日，含滞纳金）</td><td><span class="mono">¥0.00</span></td></tr>
      <tr><td>提前退租违约金（3 个月租金）</td><td><span class="mono">¥58,842.00</span></td></tr>
      <tr><td>优惠追回（免租按未履行比例 68%）</td><td><span class="mono">¥38,020.83</span></td></tr>
      <tr><td>占用费（1.5 × 日租金 × 逾期天数）</td><td><span class="mono">¥0.00</span></td></tr>
      <tr><td>水电 / 物业（抄表至交还日）</td><td><span class="mono">¥4,215.60</span></td></tr>
      <tr><td><span style="font-weight:700">抵扣合计</span></td><td><span class="mono" style="font-weight:700">¥101,078.43</span></td></tr>
      <tr><td>押金（押三）</td><td><span class="mono">−58,842.00</span></td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>测算口径校验与引用</h3>
      <div class="ckr"><span>滞纳金口径</span><span class="mono" style="color:#5b6673">0.05% / 日，自应付日次日起算</span><span class="badge b-info">引用合同</span></div>
      <div class="ckr"><span>占用费口径</span><span class="mono" style="color:#5b6673">1.5 × 日租金 × 逾期天数（暂未产生）</span><span class="badge b-gray">不适用</span></div>
      <div class="ckr"><span>不可扣项</span><span class="mono" style="color:#5b6673">自然折旧 / 无读数费用</span><span class="badge b-gray">已排除</span></div>
      <div class="ckr"><span>抵扣顺序</span><span class="mono" style="color:#5b6673">费用 → 违约金 → 租金 → 损害赔偿</span><span class="badge b-info">合同固化</span></div>
      <div class="ckr"><span>测算版本</span><span class="mono" style="color:#5b6673">CA-202X-012</span><span class="badge b-info">v1</span></div>
      <div class="ckr"><span>金额勾稽</span><span class="mono" style="color:#5b6673">明细合计 = 抵扣合计 ¥101,078.43</span><span class="badge b-ok">一致</span></div>
      <div class="badbar">测算结论：抵扣合计 <b>¥101,078.43</b>，押金（押三）−¥58,842.00 → <b>应补缴 ¥42,236.43</b>（纳入应收继续追偿）。</div>
      <div class="stp-note">测算表一经引用即<b>冻结</b>，后续以账单形式落库；调整须<b>新增版本</b>（差额与原因写入 compareAtoB 留痕），历史账单不追溯。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="3" id="stp-early-3">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 3 步 · 协商签署 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：终止协议 / 到期确认书 / 解除通知书（扫描件 + 哈希） ｜ 完成时间：2026-10-20 11:30 ｜ 附件：终止协议（双签）</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 3 步「协商签署」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 3 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>协商签署 · 文件要素</h3>
      <div class="dl">
        <span class="dt">文件类型</span><span class="dv mono">提前终止协议 + 退租确认书</span><span class="badge b-ok">已双签</span>
        <span class="dt">终止 / 到期日</span><span class="dv mono">2026-11-10</span>
        <span class="dt">违约金约定</span><span class="dv mono">3 个月租金 ¥58,842.00（已计入测算）</span>
        <span class="dt">押金处置约定</span><span class="dv mono">押金全额抵扣违约金及费用，不足部分承租方 15 日内补缴</span>
        <span class="dt">房屋恢复要求</span><span class="dv mono">按原状交还（保留不可拆固定装修）</span>
        <span class="dt">是否放弃追偿</span><span class="dv mono">否（保留追偿权）</span>
        <span class="dt">签署方式</span><span class="dv mono">电子签（双方 UKey）</span>
        <span class="dt">送达方式</span><span class="dv mono">系统站内送达 + 短信回执</span>
        <span class="dt">双方法定主体</span><span class="dv mono">客户A ↔ 出租方（同一出口 subs 主体）</span>
      </div>
      
      </div>
      <div class="card">
        <h3>签署 / 送达留痕</h3>
      <div class="ckr"><span>我方用印</span><span class="mono" style="color:#5b6673">2026-10-19</span><span class="badge b-ok">已完成</span></div>
      <div class="ckr"><span>承租方签署</span><span class="mono" style="color:#5b6673">2026-10-20 电子签</span><span class="badge b-ok">已完成</span></div>
      <div class="ckr"><span>扫描件哈希</span><span class="mono" style="color:#5b6673">sha256:9f3c…a17e</span><span class="badge b-ok">已写入</span></div>
      <div class="ckr"><span>送达回执</span><span class="mono" style="color:#5b6673">站内 + 短信已回执</span><span class="badge b-ok">完成</span></div>
      <div class="okbar">✓ 协议双签完成（2026-10-20），终止日 2026-11-10；按协议第 3 条计提违约金并追回未履行免租。</div>
      <div class="stp-note">扫描件须登记<b>原文哈希</b>，哈希一经写入不可改写；协议一经归档即作为第 5 步结算依据，不得事后改写条款。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="4" id="stp-early-4">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 4 步 · 现场验收 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：退租验收单 + 影像；对照交付标准书逐项核对 ｜ 完成时间：2026-11-01 16:40 ｜ 附件：退租验收单 + 影像 12 张</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 4 步「现场验收」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 4 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>现场验收 · 逐项核对（对照交付标准书）</h3>
      <table class="tb">
      <thead><tr><th>验收项</th><th>交付标准</th><th>现场状态</th><th>核定</th></tr></thead>
      <tbody>
      <tr><td>墙面 / 涂料</td><td>无明显污损、钉痕</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>地面 / 地毯</td><td>允许自然磨损</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>天花 / 灯具</td><td>灯具齐全可用</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>空调 VRV 2 台</td><td>可正常制冷 / 制热</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>消防（烟感 6 / 喷淋）</td><td>不得移位、封堵</td><td><span class="badge b-warn">移位 1 处</span></td><td>核定 ¥1,200.00</td></tr>
      <tr><td>弱电点位</td><td>恢复交付时数量</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>门窗 / 玻璃</td><td>无破损</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>洁具 / 茶水间</td><td>无堵塞、无破损</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>验收结论与影像</h3>
      <div class="ckr"><span>影像留痕</span><span class="mono" style="color:#5b6673">影像 12 张（含消防移位特写 2 张）</span><span class="badge b-ok">已归档</span></div>
      <div class="ckr"><span>水电表止码</span><span class="mono" style="color:#5b6673">水 12,844 / 电 98,112（2026-11-10）</span><span class="badge b-ok">双方签认</span></div>
      <div class="ckr"><span>缺损估价</span><span class="mono" style="color:#5b6673">¥1,200.00（消防移位恢复）</span><span class="badge b-warn">承租方已确认</span></div>
      <div class="ckr"><span>双人见证</span><span class="mono" style="color:#5b6673">物业 ×2（王工 / 陈主管）</span><span class="badge b-ok">已见证</span></div>
      <div class="okbar">✓ 已于 <b>2026-11-01 16:40</b> 验收通过（物业 ×2 见证）：1 项需恢复，核定扣款 ¥1,200.00，其余按自然折旧免扣。</div>
      <div class="stp-note">自然折旧与无读数费用<b>不得扣减</b>押金；仅有依据（协议条款 / 验收单 / 影像）的缺损才可核定金额。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane on" data-step="5" id="stp-early-5">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 5 步 · 费用结清 <span class="badge b-warn">进行中</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算单；水电物业抄表结算到交还日；双方签认 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已暂存第 5 步「费用结清」草稿（演示）')">保存草稿</button>
        <button class="btn btn-p btn-s" onclick="exitToast('✓ 第 5 步「费用结清」已登记并留痕，自动流转至 第 6 步「押金处理」（演示）')">提交并流转 · 第 6 步「押金处理」</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用结清 · 账单结清明细</h3>
      <table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
      <tbody>
      <tr><td>房租（含税，截至 2026-11-10）</td><td>¥38,020.83</td><td>2026-11</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
      <tr><td>物业费</td><td>¥5,040.00</td><td>2026-11</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
      <tr><td>水电（抄表 2026-11-10）</td><td>¥4,215.60</td><td>2026-11</td><td><span class="badge b-warn">待签认</span></td><td>押金抵扣</td></tr>
      <tr><td>提前退租违约金</td><td>¥58,842.00</td><td>—</td><td><span class="badge b-warn">待确认</span></td><td>押金抵扣 + 追偿</td></tr>
      <tr><td>免租追回</td><td>¥38,020.83</td><td>—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
      <tr><td>占用费</td><td>¥0.00</td><td>—</td><td><span class="badge b-gray">不适用</span></td><td>—</td></tr>
      </tbody>
      </table>
      <div class="stp-note">正常计收部分（房租 / 物业费）已结清 <b>¥43,060.83</b>；应抵扣部分 <b>¥101,078.43</b>。<br>押金 ¥58,842.00（押三）｜ 冲抵 ¥58,842.00 ｜ <b>应补缴 ¥42,236.43</b></div>
      
      </div>
      <div class="card">
        <h3>结清操作与签认</h3>
      <div class="ckr"><span>结清方式</span><span class="mono" style="color:#5b6673">押金抵扣 + 承租方补缴</span><span class="badge b-warn">待执行</span></div>
      <div class="ckr"><span>正常计收部分</span><span class="mono" style="color:#5b6673">¥43,060.83</span><span class="badge b-ok">已核销</span></div>
      <div class="ckr"><span>应抵扣部分</span><span class="mono" style="color:#5b6673">¥101,078.43</span><span class="badge b-warn">待签认</span></div>
      <div class="ckr"><span>双方签认</span><span class="mono" style="color:#5b6673">财务已签，承租方待签</span><span class="badge b-warn">待签认</span></div>
      <div class="ckr"><span>发票处理</span><span class="mono" style="color:#5b6673">末月房租已开票，违约金不开票（价外费用另开收据）</span><span class="badge b-info">按实开票</span></div>
      <div class="warnbar">结算单尚未双方签认：水电抄表 ¥4,215.60 待承租方确认后生成结算单，差额 ¥42,236.43 转应收继续追偿。</div>
      <div class="stp-note">结清顺序恒为「<b>费用 → 违约金 → 租金 → 损害赔偿</b>」；一份合同的押金只能在该合同的账单范围内抵扣，禁止跨合同冲抵。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="6" id="stp-early-6">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 6 步 · 押金处理 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：押金结算单 + 退款凭证；7–15 个工作日退还倒计时 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 5 步「费用结清」完成后才能开始第 6 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 押金处理</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 6 步「押金处理」需提交：押金结算单 + 退款凭证；7–15 个工作日退还倒计时（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>押金台账 · 抵扣明细</h3>
      <div class="dl">
        <span class="dt">押金金额</span><span class="dv mono">¥58,842.00（押三）</span>
        <span class="dt">收取形式</span><span class="dv mono">银行转账</span>
        <span class="dt">收款日 / 账户</span><span class="dv mono">2020-06-12 ／ 尾号 9027</span>
        <span class="dt">利息约定</span><span class="dv mono">不计息（合同第 5.2 条）</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>抵扣项目</th><th class="num">金额</th><th>依据</th></tr></thead>
      <tbody>
      <tr><td>违约金</td><td><span class="mono">¥58,842.00</span></td><td>终止协议第 3 条</td></tr>
      <tr><td>免租追回</td><td><span class="mono">¥38,020.83</span></td><td>补充协议追回系数 68%</td></tr>
      <tr><td>水电 / 物业</td><td><span class="mono">¥4,215.60</span></td><td>验收单 + 抄表记录</td></tr>
      <tr><td><span style="font-weight:700">押金结余</span></td><td><span class="mono" style="font-weight:700">−¥42,236.43</span></td><td>不足额，转应收追偿</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>退款执行与倒计时</h3>
      <div class="ckr"><span>退款对象校验</span><span class="mono" style="color:#5b6673">户名须与承租人一致</span><span class="badge b-ok">一致</span></div>
      <div class="ckr"><span>退款路径</span><span class="mono" style="color:#5b6673">无退款（全额抵扣后仍不足）</span><span class="badge b-gray">不适用</span></div>
      <div class="ckr"><span>审核流</span><span class="mono" style="color:#5b6673">财务制单 → 主管复核 → 出款</span><span class="badge b-gray">免出款</span></div>
      <div class="ckr"><span>退还倒计时</span><span class="mono" style="color:#5b6673">—（无应退金额）</span><span class="badge b-gray">不适用</span></div>
      <div class="ckr"><span>涉诉 / 争议校验</span><span class="mono" style="color:#5b6673">无涉诉</span><span class="badge b-ok">通过</span></div>
      <div class="badbar">押金全额冲抵后仍<b>不足 ¥42,236.43</b>：生成应收追偿单并纳入账龄分层，转入催收队列（不影响第 7、8 步推进）。</div>
      <div class="stp-note">退款必须退回<b>原缴款账户</b>；确需改其他账户的，须承租方出具书面退款授权书（盖章 + 法人签字）并归档，否则一律原路径退回。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="7" id="stp-early-7">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 7 步 · 房屋交还 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：钥匙 / 门禁 / 车位回收记录 + 遗留物处置 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 6 步「押金处理」完成后才能开始第 7 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 房屋交还</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 7 步「房屋交还」需提交：钥匙 / 门禁 / 车位回收记录 + 遗留物处置（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>钥匙 / 权限回收清单</h3>
      <table class="tb">
      <thead><tr><th>物品</th><th style="width:66px">应交</th><th style="width:66px">实收</th><th style="width:96px">状态</th><th>回收人 / 时间</th></tr></thead>
      <tbody>
      <tr><td>钥匙 2 把</td><td>2</td><td>2</td><td><span class="badge b-ok">已回收</span></td><td>物业 王工 / 2026-11-01</td></tr>
      <tr><td>门禁卡 2 张</td><td>2</td><td>2</td><td><span class="badge b-ok">已注销</span></td><td>行政 陈洁 / 2026-11-02</td></tr>
      <tr><td>停车位 1 个</td><td>1</td><td>0</td><td><span class="badge b-warn">待注销</span></td><td>待第 7 步办理</td></tr>
      <tr><td>工位家具清单</td><td>按交接单</td><td>待核</td><td><span class="badge b-gray">待交还</span></td><td>待第 7 步办理</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>交还确认与遗留物处置</h3>
      <div class="ckr"><span>实际交还日</span><span class="mono" style="color:#5b6673">—（待第 7 步）</span><span class="badge b-warn">未交还</span></div>
      <div class="ckr"><span>双方见证</span><span class="mono" style="color:#5b6673">物业 ×2 + 承租方代表</span><span class="badge b-gray">待登记</span></div>
      <div class="ckr"><span>水电止码</span><span class="mono" style="color:#5b6673">水 / 电止码待第六步抄表确认</span><span class="badge b-warn">待确认</span></div>
      <div class="ckr"><span>遗留物品</span><span class="mono" style="color:#5b6673">茶水间遗留物品 2 箱</span><span class="badge b-warn">待公告</span></div>
      <div class="ckr"><span>门禁注销回执</span><span class="mono" style="color:#5b6673">已出注销工单（未回执）</span><span class="badge b-warn">待回执</span></div>
      <div class="warnbar">尚有 2 项未回收 / 注销：停车位 1 个、家具交接单。完成前第 7 步<b>不可标记完成</b>，但不阻断第 8 步以前的财务动作。</div>
      <div class="stp-note">遗留物品处置：公告 <b>30 日</b> → 提存 / 拍卖抵债，<b>严禁断水断电 / 换锁 / 留置财物</b>；全部动作须双人见证并留存影像。交还完成仅改物管闸口，房源面积释放仍以第 8 步为准。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="8" id="stp-early-8">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 8 步 · 归档释放 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 管理员 ｜ 交付物 / 校验：退租完结确认书；房间转空置；档案齐全才允许重新投放 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 7 步「房屋交还」完成后才能开始第 8 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 归档释放</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 8 步「归档释放」需提交：退租完结确认书；房间转空置；档案齐全才允许重新投放（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>归档清单 · 八步附件齐全校验</h3>
      <table class="tb">
      <thead><tr><th style="width:34px">步</th><th style="width:100px">名称</th><th>应附文件</th><th style="width:92px">齐全</th></tr></thead>
      <tbody>
      <tr><td>1</td><td>受理立案</td><td>退租申请单</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>2</td><td>费用测算</td><td>结算测算表 v1</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>3</td><td>协商签署</td><td>终止协议 + 哈希</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>4</td><td>现场验收</td><td>验收单 + 影像 12 张</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>5</td><td>费用结清</td><td>结算单（双方签认）</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>6</td><td>押金处理</td><td>押金结算单 + 凭证</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>7</td><td>房屋交还</td><td>钥匙 / 门禁 / 车位回收记录</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>8</td><td>归档释放</td><td>退租完结确认书</td><td><span class="badge b-gray">待生成</span></td></tr>
      </tbody>
      </table>
      <div class="stp-note">缺件 3 项（第 5–7 步附件）；附件齐全才可释放面积。缺件清单来源于各步骤的必附字段校验，系统自动统计。</div>
      
      </div>
      <div class="card">
        <h3>释放确认（闸门三）</h3>
      <div class="ckr"><span>八步进度</span><span class="mono" style="color:#5b6673">第 4 / 8 步完成（当前第 5 步「费用结清」）</span><span class="badge b-warn">进行中</span></div>
      <div class="ckr"><span>未结金额</span><span class="mono" style="color:#5b6673">应补缴 ¥42,236.43（追偿中）</span><span class="badge b-warn">待处理</span></div>
      <div class="ckr"><span>附件完整性</span><span class="mono" style="color:#5b6673">缺 3 项</span><span class="badge b-bad">不满足</span></div>
      <div class="ckr"><span>涉诉 / 争议</span><span class="mono" style="color:#5b6673">无涉诉</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>面积释放前置</span><span class="mono" style="color:#5b6673">完结确认 → 房源转空置</span><span class="badge b-info">待触发</span></div>
      <div class="warnbar">释放前置未满足：<b>还差第 5–8 步</b>未完成，且存在未结尾款。</div>
      <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 5–8 步未完成，且存在未追回尾款 ¥42,236.43，八步齐备后才允许完结确认')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
      <div class="stp-note">确认后：房源状态转「<b>空置</b>」、面积计入可招租、退租档案归档七天后可借阅；未确认前房源状态保持「退租中」且<b>禁止重新投放</b>。</div>
      
      </div>
    </div>
      </div>
      </div>
          <div class="grid2o" style="margin-top:14px">
            <div class="card">
              <h3>结算测算（提前退租场景）</h3>
            <table class="tb">
              <tbody>
                <tr><td>欠租（截至交还日，含滞纳金）</td><td class="num mono">¥0.00</td></tr>
                <tr><td>提前退租违约金（3 个月租金）</td><td class="num mono">¥58,842.00</td></tr>
                <tr><td>优惠追回（免租按未履行比例 68%）</td><td class="num mono">¥38,020.83</td></tr>
                <tr><td>占用费（1.5 × 日租金 × 逾期天数）</td><td class="num mono">¥0.00</td></tr>
                <tr><td>水电 / 物业（抄表至交还日）</td><td class="num mono">¥4,215.60</td></tr>
                <tr><td style="font-weight:700">抵扣合计</td><td class="num mono" style="font-weight:700">¥101,078.43</td></tr>
                <tr><td>押金（押三）</td><td class="num mono">−¥58,842.00</td></tr>
              </tbody>
            </table>
              <div class="badbar" style="margin-top:10px">押金不足：应补缴 ¥42,236.43（纳入应收继续追偿）</div>
              <div style="font-size:11.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
                抵扣顺序（合同固化）：费用 → 违约金 → 租金 → 损害赔偿<br>
                追回依据：补充协议约定的追回系数与基数；不可扣：自然折旧、无读数费用<br>
                法律路径（违约清退）：催告 → 解除 → 诉讼 → 执行；严禁断水断电 / 换锁 / 留置财物
              </div>
            </div>
          <div class="card">
            <h3>房间释放 / 交还</h3>
            <div class="dl">
              <span class="dt">房源</span><span class="dv mono">3|A|1203</span>
              <span class="dt">当前状态</span><span class="dv mono">退租中</span><span class="badge b-info">仍计已租</span>
              <span class="dt">面积（可恢复招租）</span><span class="dv mono">168 ㎡</span>
              <span class="dt">实际交还日</span><span class="dv mono">—（待第 7 步）</span><span class="badge b-warn">未交还</span>
              <span class="dt">拆除 / 恢复要求</span><span class="dv mono">按原状交还（约定）</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;font-weight:700;margin-bottom:6px">钥匙 / 权限回收清单</div>
            <div style="font-size:12px;line-height:2;color:#5b6673">
              · 钥匙 2 把　<span class="badge b-ok">已回收</span><br>
              · 门禁卡 2 张　<span class="badge b-ok">已注销</span><br>
              · 停车位 1 个　<span class="badge b-warn">待注销</span><br>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;color:#5b6673">押金退还倒计时：验收后 7–15 个工作日</div>
            <div style="margin:6px 0 10px"><span class="badge b-info">剩余 12 个工作日（到期 2026-11-26）</span></div>
            <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 5–8 步未完成，八步齐备后才允许完结确认')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
            <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">确认后：房源转「空置」，档案归档，恢复可招租；未确认前禁止重新投放。</div>
          </div>
          </div>
          <div class="grid2" style="margin-top:14px">
          <div class="card">
            <h3>退租明细 · 基本信息</h3>
            <div class="dl">
              <span class="dt">退租单号</span><span class="dv mono">EX-202X-012</span>
              <span class="dt">关联合同</span><span class="dv mono">202X-041</span><span class="badge b-gray">已签署并生效</span>
              <span class="dt">承租人</span><span class="dv mono">客户A（T-000001）</span><span class="badge b-info">B 级</span>
              <span class="dt">房源 / 面积</span><span class="dv mono">3|A|1203 · 168 ㎡</span>
              <span class="dt">退租场景</span><span class="dv mono">提前退租</span><span class="badge b-warn">承租人发起</span>
              <span class="dt">退租原因</span><span class="dv mono">经营调整，提前迁出</span>
              <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-10-08 / 2026-11-10</span><span class="badge b-info">提前 33 天</span>
              <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2027-05-31 / 6.7 个月</span>
              <span class="dt">发起人 / 联系电话</span><span class="dv mono">李招商（招商）/ 138****0000</span>
              <span class="dt">状态流转</span><span class="dv mono">leasing → vacating</span><span class="badge b-ok">prev_lc 已留存</span>
              <span class="dt">终止协议</span><span class="dv mono">已签署（2026-10-20）</span><span class="badge b-ok">已归档</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9">取消退租须填原因并回 <b>prev_lc = leasing</b>；面积释放以第 8 步「归档释放」完结为准，未完结前仍计已租面积。</div>
          </div>
          <div class="card">
            <h3>退租明细 · 账单结清明细</h3>
            <table class="tb">
              <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
              <tbody>
                <tr><td>房租（含税，截至 2026-11-10）</td><td class="num mono">¥38,020.83</td><td class="mono" style="color:#8a96ad">2026-11</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
                <tr><td>物业费</td><td class="num mono">¥5,040.00</td><td class="mono" style="color:#8a96ad">2026-11</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
                <tr><td>水电（抄表 2026-11-10）</td><td class="num mono">¥4,215.60</td><td class="mono" style="color:#8a96ad">2026-11</td><td><span class="badge b-warn">待签认</span></td><td>押金抵扣</td></tr>
                <tr><td>提前退租违约金</td><td class="num mono">¥58,842.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-warn">待确认</span></td><td>押金抵扣 + 追偿</td></tr>
                <tr><td>免租追回</td><td class="num mono">¥38,020.83</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
                <tr><td>占用费</td><td class="num mono">¥0.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-gray">不适用</span></td><td>—</td></tr>
              </tbody>
            </table>
            <div style="margin-top:10px;font-size:11.5px;color:#8a96ad;line-height:1.9">正常计收部分（房租 / 物业费）已结清 <b>¥43,060.83</b>；应抵扣部分 <b>¥101,078.43</b>。<br>押金 ¥58,842.00（押三）｜ 冲抵 ¥58,842.00 ｜ <b>应补缴 ¥42,236.43</b></div>
          </div>
          </div>
          <div class="card t" style="margin-top:14px">
            <table class="tb">
              <thead><tr><th style="width:34px">步</th><th style="width:110px">名称</th><th>交付物 / 校验</th><th style="width:90px">状态</th><th style="width:90px">责任人</th><th style="width:150px">完成时间 / 附件</th></tr></thead>
              <tbody>
              <tr style="cursor:pointer" onclick="exitStep('early',1)"><td>1</td><td>受理立案</td><td>退租申请单；确认合同可退、无进行中变更</td><td><span class="badge b-ok">已完成</span></td><td>招商</td><td class="mono">10-08 09:20 ｜ 申请单</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',2)"><td>2</td><td>费用测算</td><td>结算测算表（欠费 / 违约金 / 追回 / 占用费）</td><td><span class="badge b-ok">已完成</span></td><td>财务</td><td class="mono">10-12 14:05 ｜ 测算表</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',3)"><td>3</td><td>协商签署</td><td>终止协议 / 退租确认书（扫描件 + 哈希）</td><td><span class="badge b-ok">已完成</span></td><td>招商</td><td class="mono">10-20 11:30 ｜ 终止协议</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',4)"><td>4</td><td>现场验收</td><td>退租验收单 + 影像；对照交付标准书逐项核对</td><td><span class="badge b-ok">已完成</span></td><td>物业</td><td class="mono">11-01 16:40 ｜ 验收单 + 影像</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',5)"><td style="font-weight:700">5</td><td style="font-weight:700">费用结清</td><td>结算单；水电物业抄表结算到交还日；双方签认</td><td><span class="badge b-warn">进行中</span></td><td>财务</td><td class="mono">抄表待确认…</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',6)"><td>6</td><td>押金处理</td><td>押金结算单 + 退款凭证；7–15 个工作日退还倒计时</td><td><span class="badge b-gray">未开始</span></td><td>财务</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',7)"><td>7</td><td>房屋交还</td><td>钥匙 / 门禁 / 车位回收记录</td><td><span class="badge b-gray">未开始</span></td><td>物业</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('early',8)"><td>8</td><td>归档释放</td><td>退租完结确认书；房间转空置；档案齐全才允许重新投放</td><td><span class="badge b-gray">未开始</span></td><td>管理员</td><td class="mono">—</td></tr>
              </tbody>
            </table>
          </div>
          <div class="hint">当前待办：第 5 步「费用结清」— 水电抄表确认 + 结算单双方签认（财务）｜ 流程日志：08:12 第 4 步完成（物业）｜ 昨日 15:40 协商签署完成（招商）。步骤不可跳过（可回退），每步附件留痕。</div>
        </div>
        <div class="exit-pane" data-scene="到期退租">
          <div style="display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:12px">
            <div>
              <div style="font-size:15px;font-weight:700">退租单 EX-202X-009 · 合同 202X-018 客户C <span class="badge b-warn" style="margin-left:6px">到期退租</span> <span class="badge b-info" style="margin-left:4px">退租中</span></div>
              <div style="font-size:11.5px;color:#8a96ad;margin-top:3px">房源 2|B|0805 · 96 ㎡ ｜ 期望交还日 2026-10-31 ｜ 发起人 李招商（招商） ｜ 状态流转 leasing → vacating（prev_lc = leasing）</div>
            </div>
            <div style="margin-left:auto;display:inline-flex;gap:8px">
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成退租单 PDF（演示）：含八步附件清单与哈希')">导出退租单</button>
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 取消退租须填原因，lc 回退至 leasing（演示）')">取消退租</button>
            </div>
          </div>
          <div class="okbar">到期退租：合同自然到期且确认不续签；到期前 60 天进入「续 / 退决策」提醒（EXIT_DECISION）；<b>不计违约金、不追回免租</b>，按账实清算后退押金。</div>
        <div class="steps" id="steps-expire">
            <div class="st done pick" onclick="exitStep('expire',1)" style="border-color: transparent;"><span class="c">1</span><div>受理立案</div></div>
            <div class="st done pick" onclick="exitStep('expire',2)" style="border-color: transparent;"><span class="c">2</span><div>费用测算</div></div>
            <div class="st done pick" onclick="exitStep('expire',3)" style="border-color: transparent;"><span class="c">3</span><div>协商签署</div></div>
            <div class="st done pick" onclick="exitStep('expire',4)" style="border-color: transparent; background-color: transparent;"><span class="c">4</span><div>现场验收</div></div>
            <div class="st done pick" onclick="exitStep('expire',5)" style="border-color: transparent; background-color: transparent;"><span class="c">5</span><div>费用结清</div></div>
            <div class="st done pick" onclick="exitStep('expire',6)" style="border-color: transparent;"><span class="c">6</span><div>押金处理</div></div>
            <div class="st cur pick sel" onclick="exitStep('expire',7)" style="border-color: transparent;"><span class="c">7</span><div>房屋交还</div></div>
            <div class="st pick" onclick="exitStep('expire',8)" style="border-color: transparent;"><span class="c">8</span><div>归档释放</div></div>
          </div>
      <div class="stp-wrap" id="stp-expire">
        <div class="stp-note">👇 点击上方步骤条（或下方「八步清单」任一行）查看该步骤的完整办理界面；已完成步骤<b>只读</b>（仅可回退，须审批），八步<b>不可跳过</b>，未开始步骤的操作按钮一律置灰。</div>
      <div class="stp-pane" data-step="1" id="stp-expire-1">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 1 步 · 受理立案 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：退租申请单；确认合同生命周期可退、无进行中变更 ｜ 完成时间：2026-09-15 10:02 ｜ 附件：退租申请单（不续签确认）</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 1 步「受理立案」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 1 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>退租申请 · 受理登记</h3>
      <div class="dl">
        <span class="dt">退租单号</span><span class="dv mono">EX-202X-009</span>
        <span class="dt">关联合同</span><span class="dv mono">202X-018</span><span class="badge b-gray">已到期</span>
        <span class="dt">承租人</span><span class="dv mono">客户C（T-000003）</span><span class="badge b-bad">C 级</span>
        <span class="dt">房源 / 面积</span><span class="dv mono">2|B|0805 · 96 ㎡</span>
        <span class="dt">申请渠道</span><span class="dv mono">到期前 60 天 EXIT_DECISION 提醒 → 承租人不续签确认</span><span class="badge b-info">自然到期</span>
        <span class="dt">申请人 / 联系电话</span><span class="dv mono">李招商（招商）/ 137****2222</span>
        <span class="dt">退租原因</span><span class="dv mono">到期不续签，迁至自有办公</span>
        <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-09-15 / 2026-10-31</span><span class="badge b-ok">提前 46 天</span>
        <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2026-10-31 / 0 个月</span>
        <span class="dt">备注</span><span class="dv mono">系统于到期前 60 天自动生成续 / 退决策提醒，客户书面确认不续签。</span>
      </div>
      
      </div>
      <div class="card">
        <h3>立案校验（闸门一）</h3>
      <div class="ckr"><span>合同生命周期可退</span><span class="mono" style="color:#5b6673">leasing → vacating</span><span class="badge b-ok">允许</span></div>
      <div class="ckr"><span>无进行中变更单</span><span class="mono" style="color:#5b6673">无在办变更</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>无重复在办退租单</span><span class="mono" style="color:#5b6673">按 202X-018 幂等校验</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>房源可释放校验</span><span class="mono" style="color:#5b6673">0805 无在办预订 / 拆分</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>提前通知期</span><span class="mono" style="color:#5b6673">不适用（自然到期）</span><span class="badge b-gray">免校验</span></div>
      <div class="ckr"><span>prev_lc 留存</span><span class="mono" style="color:#5b6673">prev_lc = leasing</span><span class="badge b-ok">已留存</span></div>
      <div class="ckr"><span>发起主体校验</span><span class="mono" style="color:#5b6673">到期流程由 EXIT_DECISION（到期前 60 天续 / 退决策）自动提醒触发</span><span class="badge b-ok">通过</span></div>
      <div class="okbar">✓ 已于 <b>2026-09-15 10:02</b> 立案：由「到期前 60 天续 / 退决策」提醒触发，leasing → <b>vacating</b>，prev_lc = leasing。</div>
      <div class="stp-note">立案后：lc 由 <b>leasing</b> 转 <b>vacating</b>，prev_lc 留存用于取消退租时回退；房源仍计「已租」面积，禁止直接投放。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="2" id="stp-expire-2">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 2 步 · 费用测算 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算测算表（欠费 / 违约金 / 追回 / 占用费） ｜ 完成时间：2026-09-20 15:30 ｜ 附件：结算测算表 v1</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 2 步「费用测算」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 2 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用测算 · 参数与明细</h3>
      <div class="dl">
        <span class="dt">结算基准日</span><span class="dv mono">2026-10-31（合同到期日）</span>
        <span class="dt">合同月租金</span><span class="dv mono">¥21,600.00</span>
        <span class="dt">成交单价</span><span class="dv mono">¥7.50 / ㎡ / 天</span>
        <span class="dt">押金</span><span class="dv mono">43,200.00（押二）</span>
        <span class="dt">已享免租</span><span class="dv mono">30 天（已完整履行）</span>
        <span class="dt">剩余租期</span><span class="dv mono">0 个月</span>
        <span class="dt">违约金口径</span><span class="dv mono">到期退租不计违约金（自然到期）</span>
        <span class="dt">免租追回口径</span><span class="dv mono">免租已完整履行，不追回</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th></tr></thead>
      <tbody>
      <tr><td>房租（截至到期日 2026-10-31）</td><td><span class="mono">¥0.00</span></td></tr>
      <tr><td>物业费</td><td><span class="mono">¥0.00</span></td></tr>
      <tr><td>提前退租违约金</td><td><span class="mono">—（不适用）</span></td></tr>
      <tr><td>优惠追回</td><td><span class="mono">—（不适用）</span></td></tr>
      <tr><td>水电 / 物业（抄表至交还日）</td><td><span class="mono">¥1,286.40</span></td></tr>
      <tr><td><span style="font-weight:700">抵扣合计</span></td><td><span class="mono" style="font-weight:700">¥1,286.40</span></td></tr>
      <tr><td>押金（押二）</td><td><span class="mono">−43,200.00</span></td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>测算口径校验与引用</h3>
      <div class="ckr"><span>滞纳金口径</span><span class="mono" style="color:#5b6673">不适用（无逾期）</span><span class="badge b-info">引用合同</span></div>
      <div class="ckr"><span>占用费口径</span><span class="mono" style="color:#5b6673">不适用（已按期交还）</span><span class="badge b-gray">不适用</span></div>
      <div class="ckr"><span>不可扣项</span><span class="mono" style="color:#5b6673">自然折旧 / 无读数费用</span><span class="badge b-gray">已排除</span></div>
      <div class="ckr"><span>抵扣顺序</span><span class="mono" style="color:#5b6673">费用 → 违约金 → 租金 → 损害赔偿</span><span class="badge b-info">合同固化</span></div>
      <div class="ckr"><span>测算版本</span><span class="mono" style="color:#5b6673">CA-202X-009</span><span class="badge b-info">v1</span></div>
      <div class="ckr"><span>金额勾稽</span><span class="mono" style="color:#5b6673">明细合计 = 抵扣合计 ¥1,286.40</span><span class="badge b-ok">一致</span></div>
      <div class="okbar">测算结论：抵扣合计 <b>¥1,286.40</b>，押金（押二）−¥43,200.00 → <b>应退 ¥41,913.60</b>（验收后 7–15 个工作日退还）。</div>
      <div class="stp-note">测算表一经引用即<b>冻结</b>，后续以账单形式落库；调整须<b>新增版本</b>（差额与原因写入 compareAtoB 留痕），历史账单不追溯。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="3" id="stp-expire-3">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 3 步 · 协商签署 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：终止协议 / 到期确认书 / 解除通知书（扫描件 + 哈希） ｜ 完成时间：2026-09-26 09:40 ｜ 附件：到期不续签确认书</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 3 步「协商签署」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 3 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>协商签署 · 文件要素</h3>
      <div class="dl">
        <span class="dt">文件类型</span><span class="dv mono">到期终止确认书（无需另行签署终止协议）</span><span class="badge b-ok">已面签</span>
        <span class="dt">终止 / 到期日</span><span class="dv mono">2026-10-31（合同到期日）</span>
        <span class="dt">违约金约定</span><span class="dv mono">不计违约金（自然到期）</span>
        <span class="dt">押金处置约定</span><span class="dv mono">押金清算后 7–15 个工作日原路径退还</span>
        <span class="dt">房屋恢复要求</span><span class="dv mono">恢复毛坯（隔墙拆除、地面恢复）</span>
        <span class="dt">是否放弃追偿</span><span class="dv mono">—（无追偿事项）</span>
        <span class="dt">签署方式</span><span class="dv mono">纸质签字（面签）</span>
        <span class="dt">送达方式</span><span class="dv mono">现场签收 + 系统归档</span>
        <span class="dt">双方法定主体</span><span class="dv mono">客户C ↔ 出租方（同一出口 subs 主体）</span>
      </div>
      
      </div>
      <div class="card">
        <h3>签署 / 送达留痕</h3>
      <div class="ckr"><span>我方用印</span><span class="mono" style="color:#5b6673">2026-09-25</span><span class="badge b-ok">已完成</span></div>
      <div class="ckr"><span>承租方签署</span><span class="mono" style="color:#5b6673">2026-09-26 面签</span><span class="badge b-ok">已完成</span></div>
      <div class="ckr"><span>扫描件哈希</span><span class="mono" style="color:#5b6673">sha256:4b81…c0d2</span><span class="badge b-ok">已写入</span></div>
      <div class="ckr"><span>到期自动终止条款</span><span class="mono" style="color:#5b6673">合同第 11.1 条</span><span class="badge b-info">免签</span></div>
      <div class="okbar">✓ 到期不续签确认书已签署（2026-09-26）；<b>无需另行签署终止协议</b>，合同到期日 2026-10-31 即为终止日。</div>
      <div class="stp-note">扫描件须登记<b>原文哈希</b>，哈希一经写入不可改写；到期场景不触发催收路径；如需续签应在到期前 30 天发起议租流程。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="4" id="stp-expire-4">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 4 步 · 现场验收 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：退租验收单 + 影像；对照交付标准书逐项核对 ｜ 完成时间：2026-10-31 11:00 ｜ 附件：退租验收单 + 影像 9 张</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 4 步「现场验收」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 4 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>现场验收 · 逐项核对（对照交付标准书）</h3>
      <table class="tb">
      <thead><tr><th>验收项</th><th>交付标准</th><th>现场状态</th><th>核定</th></tr></thead>
      <tbody>
      <tr><td>隔墙拆除</td><td>恢复毛坯（全部拆除）</td><td><span class="badge b-ok">已拆除</span></td><td>无扣款</td></tr>
      <tr><td>地面恢复</td><td>原砂浆面 / 无破损</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>天花 / 灯具</td><td>恢复交付状态</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>空调 VRV 1 台</td><td>可正常运行</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>消防（烟感 3 / 喷淋）</td><td>不得移位、封堵</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>弱电点位</td><td>恢复交付数量</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      <tr><td>门窗 / 玻璃</td><td>无破损</td><td><span class="badge b-warn">1 扇划痕</span></td><td>自然折旧免扣</td></tr>
      <tr><td>洁具 / 茶水间</td><td>无堵塞、无破损</td><td><span class="badge b-ok">合格</span></td><td>无扣款</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>验收结论与影像</h3>
      <div class="ckr"><span>影像留痕</span><span class="mono" style="color:#5b6673">影像 9 张（含隔墙拆除后全景）</span><span class="badge b-ok">已归档</span></div>
      <div class="ckr"><span>水电表止码</span><span class="mono" style="color:#5b6673">水 6,120 / 电 41,338（2026-10-31）</span><span class="badge b-ok">双方签认</span></div>
      <div class="ckr"><span>缺损估价</span><span class="mono" style="color:#5b6673">¥0.00（仅有自然折旧）</span><span class="badge b-ok">免扣</span></div>
      <div class="ckr"><span>双人见证</span><span class="mono" style="color:#5b6673">物业 ×2（吴工 / 林主管）</span><span class="badge b-ok">已见证</span></div>
      <div class="okbar">✓ 已于 <b>2026-10-31 11:00</b> 验收通过（恢复毛坯已达标）：仅 1 扇门窗划痕，按自然折旧免扣。</div>
      <div class="stp-note">自然折旧与无读数费用<b>不得扣减</b>押金；到期退租按账实清算后<b>全额退还</b>剩余押金。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="5" id="stp-expire-5">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 5 步 · 费用结清 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算单；水电物业抄表结算到交还日；双方签认 ｜ 完成时间：2026-11-02 16:20 ｜ 附件：结算单（双方签认）</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 5 步「费用结清」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 5 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用结清 · 账单结清明细</h3>
      <table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
      <tbody>
      <tr><td>房租（含税，截至 2026-10-31）</td><td>¥21,600.00</td><td>2026-10</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
      <tr><td>物业费</td><td>¥2,880.00</td><td>2026-10</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
      <tr><td>水电（抄表 2026-10-31）</td><td>¥1,286.40</td><td>2026-10</td><td><span class="badge b-ok">已抵扣</span></td><td>押金抵扣</td></tr>
      <tr><td>提前退租违约金</td><td>—</td><td>—</td><td><span class="badge b-gray">不适用</span></td><td>到期不续签不计违约金</td></tr>
      <tr><td>免租追回</td><td>—</td><td>—</td><td><span class="badge b-gray">不适用</span></td><td>已完整履行租期</td></tr>
      <tr><td>占用费</td><td>¥0.00</td><td>—</td><td><span class="badge b-gray">不适用</span></td><td>已按期交还</td></tr>
      </tbody>
      </table>
      <div class="stp-note">正常计收部分（房租 / 物业费）已结清 <b>¥24,480.00</b>；应抵扣部分 <b>¥1,286.40</b>。<br>押金 ¥43,200.00（押二）｜ 冲抵 ¥1,286.40 ｜ <b>应退 ¥41,913.60</b></div>
      
      </div>
      <div class="card">
        <h3>结清操作与签认</h3>
      <div class="ckr"><span>结清方式</span><span class="mono" style="color:#5b6673">押金抵扣后退还结余</span><span class="badge b-ok">已执行</span></div>
      <div class="ckr"><span>正常计收部分</span><span class="mono" style="color:#5b6673">¥24,480.00</span><span class="badge b-ok">已核销</span></div>
      <div class="ckr"><span>应抵扣部分</span><span class="mono" style="color:#5b6673">¥1,286.40</span><span class="badge b-warn">待签认</span></div>
      <div class="ckr"><span>双方签认</span><span class="mono" style="color:#5b6673">双方已签认</span><span class="badge b-ok">完成</span></div>
      <div class="ckr"><span>发票处理</span><span class="mono" style="color:#5b6673">末月房租已开票；水电按实开专用发票</span><span class="badge b-info">按实开票</span></div>
      <div class="okbar">✓ 结算单已于 <b>2026-11-02 16:20</b> 双方签认：结余 ¥41,913.60 待第 6 步退还。</div>
      <div class="stp-note">结清顺序恒为「<b>费用 → 违约金 → 租金 → 损害赔偿</b>」；一份合同的押金只能在该合同的账单范围内抵扣，禁止跨合同冲抵。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="6" id="stp-expire-6">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 6 步 · 押金处理 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：押金结算单 + 退款凭证；7–15 个工作日退还倒计时 ｜ 完成时间：2026-11-03 09:05 ｜ 附件：押金结算单</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 6 步「押金处理」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 6 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>押金台账 · 抵扣明细</h3>
      <div class="dl">
        <span class="dt">押金金额</span><span class="dv mono">¥43,200.00（押二）</span>
        <span class="dt">收取形式</span><span class="dv mono">银行转账</span>
        <span class="dt">收款日 / 账户</span><span class="dv mono">2021-05-08 ／ 尾号 9027</span>
        <span class="dt">利息约定</span><span class="dv mono">不计息（合同第 5.2 条）</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>抵扣项目</th><th class="num">金额</th><th>依据</th></tr></thead>
      <tbody>
      <tr><td>水电 / 物业</td><td><span class="mono">¥1,286.40</span></td><td>验收单 + 抄表记录</td></tr>
      <tr><td><span style="font-weight:700">押金结余</span></td><td><span class="mono" style="font-weight:700">¥41,913.60</span></td><td>应退承租方</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>退款执行与倒计时</h3>
      <div class="ckr"><span>退款对象校验</span><span class="mono" style="color:#5b6673">户名须与承租人一致</span><span class="badge b-ok">一致</span></div>
      <div class="ckr"><span>退款路径</span><span class="mono" style="color:#5b6673">原缴款账户退回（尾号 9027）</span><span class="badge b-ok">原路径</span></div>
      <div class="ckr"><span>审核流</span><span class="mono" style="color:#5b6673">财务制单 → 主管复核 → 出款</span><span class="badge b-ok">已出款</span></div>
      <div class="ckr"><span>退还倒计时</span><span class="mono" style="color:#5b6673">剩余 5 个工作日（到期 2026-11-07）</span><span class="badge b-info">倒计时中</span></div>
      <div class="ckr"><span>涉诉 / 争议校验</span><span class="mono" style="color:#5b6673">无涉诉</span><span class="badge b-ok">通过</span></div>
      <div class="okbar">✓ 押金结算单已于 <b>2026-11-03 09:05</b> 出具：原路径退款 ¥41,913.60，预计 2026-11-07 前到账（7–15 个工作日口径）。</div>
      <div class="stp-note">退款必须退回<b>原缴款账户</b>；确需改其他账户的，须承租方出具书面退款授权书（盖章 + 法人签字）并归档，否则一律原路径退回。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane on" data-step="7" id="stp-expire-7">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 7 步 · 房屋交还 <span class="badge b-warn">进行中</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：钥匙 / 门禁 / 车位回收记录 + 遗留物处置 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已暂存第 7 步「房屋交还」草稿（演示）')">保存草稿</button>
        <button class="btn btn-p btn-s" onclick="exitToast('✓ 第 7 步「房屋交还」已登记并留痕，自动流转至 第 8 步「归档释放」（演示）')">提交并流转 · 第 8 步「归档释放」</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>钥匙 / 权限回收清单</h3>
      <table class="tb">
      <thead><tr><th>物品</th><th style="width:66px">应交</th><th style="width:66px">实收</th><th style="width:96px">状态</th><th>回收人 / 时间</th></tr></thead>
      <tbody>
      <tr><td>钥匙 1 把</td><td>1</td><td>1</td><td><span class="badge b-ok">已回收</span></td><td>物业 吴工 / 2026-10-31</td></tr>
      <tr><td>门禁卡 1 张</td><td>1</td><td>1</td><td><span class="badge b-ok">已注销</span></td><td>行政 陈洁 / 2026-11-01</td></tr>
      <tr><td>停车位 0 个</td><td>0</td><td>0</td><td><span class="badge b-gray">无</span></td><td>—</td></tr>
      <tr><td>工位家具清单</td><td>按交接单</td><td>按交接单</td><td><span class="badge b-ok">已交还</span></td><td>物业 吴工 / 2026-10-31</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>交还确认与遗留物处置</h3>
      <div class="ckr"><span>实际交还日</span><span class="mono" style="color:#5b6673">2026-10-31</span><span class="badge b-ok">已按期交还</span></div>
      <div class="ckr"><span>双方见证</span><span class="mono" style="color:#5b6673">物业 ×2 + 承租方行政</span><span class="badge b-ok">已见证</span></div>
      <div class="ckr"><span>水电止码</span><span class="mono" style="color:#5b6673">水 6,120 / 电 41,338（双方签认）</span><span class="badge b-ok">已签认</span></div>
      <div class="ckr"><span>遗留物品</span><span class="mono" style="color:#5b6673">无遗留物</span><span class="badge b-ok">已清空</span></div>
      <div class="ckr"><span>门禁注销回执</span><span class="mono" style="color:#5b6673">门禁注销回执已归档</span><span class="badge b-ok">已回执</span></div>
      <div class="warnbar">实物已全部回收；<b>尚缺 2 份凭证影像</b>（钥匙回收凭证、门禁注销回执）未上传，补齐后方可标记第 7 步完成。</div>
      <div class="stp-note">遗留物品处置：公告 <b>30 日</b> → 提存 / 拍卖抵债，<b>严禁断水断电 / 换锁 / 留置财物</b>；全部动作须双人见证并留存影像。交还完成仅改物管闸口，房源面积释放仍以第 8 步为准。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="8" id="stp-expire-8">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 8 步 · 归档释放 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 管理员 ｜ 交付物 / 校验：退租完结确认书；房间转空置；档案齐全才允许重新投放 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 7 步「房屋交还」完成后才能开始第 8 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 归档释放</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 8 步「归档释放」需提交：退租完结确认书；房间转空置；档案齐全才允许重新投放（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>归档清单 · 八步附件齐全校验</h3>
      <table class="tb">
      <thead><tr><th style="width:34px">步</th><th style="width:100px">名称</th><th>应附文件</th><th style="width:92px">齐全</th></tr></thead>
      <tbody>
      <tr><td>1</td><td>受理立案</td><td>退租申请单</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>2</td><td>费用测算</td><td>结算测算表 v1</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>3</td><td>协商签署</td><td>到期确认书 + 哈希</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>4</td><td>现场验收</td><td>验收单 + 影像 9 张</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>5</td><td>费用结清</td><td>结算单（双方签认）</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>6</td><td>押金处理</td><td>押金结算单 + 退款凭证</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>7</td><td>房屋交还</td><td>钥匙 / 门禁回收凭证</td><td><span class="badge b-warn">缺凭证影像</span></td></tr>
      <tr><td>8</td><td>归档释放</td><td>退租完结确认书</td><td><span class="badge b-gray">待生成</span></td></tr>
      </tbody>
      </table>
      <div class="stp-note">仅第 7 步缺 2 份凭证影像；补齐后即可释放面积（96 ㎡ → 可招租）。</div>
      
      </div>
      <div class="card">
        <h3>释放确认（闸门三）</h3>
      <div class="ckr"><span>八步进度</span><span class="mono" style="color:#5b6673">第 6 / 8 步完成（当前第 7 步「房屋交还」）</span><span class="badge b-warn">进行中</span></div>
      <div class="ckr"><span>未结金额</span><span class="mono" style="color:#5b6673">无未结（应退 ¥41,913.60 已出款）</span><span class="badge b-ok">已结清</span></div>
      <div class="ckr"><span>附件完整性</span><span class="mono" style="color:#5b6673">缺 1 项</span><span class="badge b-warn">不满足</span></div>
      <div class="ckr"><span>涉诉 / 争议</span><span class="mono" style="color:#5b6673">无涉诉</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>面积释放前置</span><span class="mono" style="color:#5b6673">完结确认 → 房源转空置</span><span class="badge b-info">待触发</span></div>
      <div class="warnbar">释放前置未满足：<b>还差第 7–8 步</b>（钥匙回收凭证与门禁注销回执尚未补齐）。</div>
      <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 7–8 步未完成（钥匙回收凭证 / 门禁注销回执待上传），八步齐备后才允许完结确认')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
      <div class="stp-note">确认后：房源状态转「<b>空置</b>」、面积计入可招租、退租档案归档七天后可借阅；未确认前房源状态保持「退租中」且<b>禁止重新投放</b>。</div>
      
      </div>
    </div>
      </div>
      </div>
          <div class="grid2o" style="margin-top:14px">
            <div class="card">
              <h3>结算测算（到期退租场景）</h3>
            <table class="tb">
              <tbody>
                <tr><td>房租（截至到期日 2026-10-31）</td><td class="num mono">¥0.00</td></tr>
                <tr><td>物业费</td><td class="num mono">¥0.00</td></tr>
                <tr><td>提前退租违约金</td><td class="num mono">—（不适用）</td></tr>
                <tr><td>优惠追回</td><td class="num mono">—（不适用）</td></tr>
                <tr><td>水电 / 物业（抄表至交还日）</td><td class="num mono">¥1,286.40</td></tr>
                <tr><td style="font-weight:700">抵扣合计</td><td class="num mono" style="font-weight:700">¥1,286.40</td></tr>
                <tr><td>押金（押二）</td><td class="num mono">−¥43,200.00</td></tr>
              </tbody>
            </table>
              <div class="okbar" style="margin-top:10px">押金结余：应退 ¥41,913.60（验收后 7–15 个工作日退还）</div>
              <div style="font-size:11.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
                抵扣顺序（合同固化）：费用 → 违约金 → 租金 → 损害赔偿<br>
                追回依据：补充协议约定的追回系数与基数；不可扣：自然折旧、无读数费用<br>
                到期退租不适用催收路径；如需续签应在到期前 30 天发起议租流程
              </div>
            </div>
          <div class="card">
            <h3>房间释放 / 交还</h3>
            <div class="dl">
              <span class="dt">房源</span><span class="dv mono">2|B|0805</span>
              <span class="dt">当前状态</span><span class="dv mono">退租中</span><span class="badge b-info">仍计已租</span>
              <span class="dt">面积（可恢复招租）</span><span class="dv mono">96 ㎡</span>
              <span class="dt">实际交还日</span><span class="dv mono">2026-10-31</span><span class="badge b-ok">已按期交还</span>
              <span class="dt">拆除 / 恢复要求</span><span class="dv mono">恢复毛坯（约定）</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;font-weight:700;margin-bottom:6px">钥匙 / 权限回收清单</div>
            <div style="font-size:12px;line-height:2;color:#5b6673">
              · 钥匙 1 把　<span class="badge b-ok">已回收</span><br>
              · 门禁卡 1 张　<span class="badge b-ok">已注销</span><br>
              · 停车位 0 个　<span class="badge b-gray">无</span><br>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;color:#5b6673">押金退还倒计时：验收后 7–15 个工作日</div>
            <div style="margin:6px 0 10px"><span class="badge b-info">剩余 5 个工作日（到期 2026-11-07）</span></div>
            <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 7–8 步未完成，八步齐备后才允许完结确认')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
            <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">确认后：房源转「空置」，档案归档，恢复可招租；未确认前禁止重新投放。</div>
          </div>
          </div>
          <div class="grid2" style="margin-top:14px">
          <div class="card">
            <h3>退租明细 · 基本信息</h3>
            <div class="dl">
              <span class="dt">退租单号</span><span class="dv mono">EX-202X-009</span>
              <span class="dt">关联合同</span><span class="dv mono">202X-018</span><span class="badge b-gray">已到期</span>
              <span class="dt">承租人</span><span class="dv mono">客户C（T-000003）</span><span class="badge b-bad">C 级</span>
              <span class="dt">房源 / 面积</span><span class="dv mono">2|B|0805 · 96 ㎡</span>
              <span class="dt">退租场景</span><span class="dv mono">到期退租</span><span class="badge b-info">自然到期</span>
              <span class="dt">退租原因</span><span class="dv mono">到期不续签，迁至自有办公</span>
              <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-09-15 / 2026-10-31</span><span class="badge b-ok">提前 46 天</span>
              <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2026-10-31 / 0 个月</span>
              <span class="dt">发起人 / 联系电话</span><span class="dv mono">李招商（招商）/ 137****2222</span>
              <span class="dt">状态流转</span><span class="dv mono">leasing → vacating</span><span class="badge b-ok">prev_lc 已留存</span>
              <span class="dt">终止协议</span><span class="dv mono">—（到期自动终止）</span><span class="badge b-gray">无需签署</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9">到期退租由系统<b>提前 60 天自动提醒</b>发起；承租人在提醒后明确不续签的，合同到期日即为交还日，不再另行签署终止协议。</div>
          </div>
          <div class="card">
            <h3>退租明细 · 账单结清明细</h3>
            <table class="tb">
              <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
              <tbody>
                <tr><td>房租（含税，截至 2026-10-31）</td><td class="num mono">¥21,600.00</td><td class="mono" style="color:#8a96ad">2026-10</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
                <tr><td>物业费</td><td class="num mono">¥2,880.00</td><td class="mono" style="color:#8a96ad">2026-10</td><td><span class="badge b-ok">已核销</span></td><td>正常结清</td></tr>
                <tr><td>水电（抄表 2026-10-31）</td><td class="num mono">¥1,286.40</td><td class="mono" style="color:#8a96ad">2026-10</td><td><span class="badge b-warn">待签认</span></td><td>押金抵扣</td></tr>
                <tr><td>提前退租违约金</td><td class="num mono">—</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-gray">不适用</span></td><td>到期不续签不计违约金</td></tr>
                <tr><td>免租追回</td><td class="num mono">—</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-gray">不适用</span></td><td>已完整履行租期</td></tr>
                <tr><td>占用费</td><td class="num mono">¥0.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-gray">不适用</span></td><td>已按期交还</td></tr>
              </tbody>
            </table>
            <div style="margin-top:10px;font-size:11.5px;color:#8a96ad;line-height:1.9">正常计收部分（房租 / 物业费）已结清 <b>¥24,480.00</b>；应抵扣部分 <b>¥1,286.40</b>。<br>押金 ¥43,200.00（押二）｜ 冲抵 ¥1,286.40 ｜ <b>应退 ¥41,913.60</b></div>
          </div>
          </div>
          <div class="card t" style="margin-top:14px">
            <table class="tb">
              <thead><tr><th style="width:34px">步</th><th style="width:110px">名称</th><th>交付物 / 校验</th><th style="width:90px">状态</th><th style="width:90px">责任人</th><th style="width:150px">完成时间 / 附件</th></tr></thead>
              <tbody>
              <tr style="cursor:pointer" onclick="exitStep('expire',1)"><td>1</td><td>受理立案</td><td>退租申请单；确认合同可退、无进行中变更</td><td><span class="badge b-ok">已完成</span></td><td>招商</td><td class="mono">09-15 10:02 ｜ 申请单</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',2)"><td>2</td><td>费用测算</td><td>结算测算表（欠费 / 违约金 / 追回 / 占用费）</td><td><span class="badge b-ok">已完成</span></td><td>财务</td><td class="mono">09-20 15:30 ｜ 测算表</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',3)"><td>3</td><td>协商签署</td><td>终止协议 / 退租确认书（扫描件 + 哈希）</td><td><span class="badge b-ok">已完成</span></td><td>招商</td><td class="mono">09-26 09:40 ｜ 到期确认书</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',4)"><td>4</td><td>现场验收</td><td>退租验收单 + 影像；对照交付标准书逐项核对</td><td><span class="badge b-ok">已完成</span></td><td>物业</td><td class="mono">10-31 11:00 ｜ 验收单 + 影像</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',5)"><td>5</td><td>费用结清</td><td>结算单；水电物业抄表结算到交还日；双方签认</td><td><span class="badge b-ok">已完成</span></td><td>财务</td><td class="mono">11-02 16:20 ｜ 结算单双方签认</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',6)"><td>6</td><td>押金处理</td><td>押金结算单 + 退款凭证；7–15 个工作日退还倒计时</td><td><span class="badge b-ok">已完成</span></td><td>财务</td><td class="mono">11-03 09:05 ｜ 押金结算单</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',7)"><td style="font-weight:700">7</td><td style="font-weight:700">房屋交还</td><td>钥匙 / 门禁 / 车位回收记录</td><td><span class="badge b-warn">进行中</span></td><td>物业</td><td class="mono">钥匙已回收，待归档凭证…</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('expire',8)"><td>8</td><td>归档释放</td><td>退租完结确认书；房间转空置；档案齐全才允许重新投放</td><td><span class="badge b-gray">未开始</span></td><td>管理员</td><td class="mono">—</td></tr>
              </tbody>
            </table>
          </div>
          <div class="hint">当前待办：第 7 步「房屋交还」— 补录钥匙回收凭证与门禁注销记录（物业）｜ 流程日志：今日 09:05 第 6 步完成（财务）｜ 11-02 16:20 第 5 步完成（财务）。八步齐备后自动进入第 8 步归档释放。</div>
        </div>
        <div class="exit-pane on" data-scene="违约清退">
          <div style="display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:12px">
            <div>
              <div style="font-size:15px;font-weight:700">退租单 EX-202X-014 · 合同 202X-027 客户B <span class="badge b-warn" style="margin-left:6px">违约清退</span> <span class="badge b-info" style="margin-left:4px">退租中</span></div>
              <div style="font-size:11.5px;color:#8a96ad;margin-top:3px">房源 3|A|1008 · 210 ㎡ ｜ 期望交还日 2026-10-31 ｜ 发起人 李招商（招商）· 协同法务 ｜ 状态流转 leasing → vacating（prev_lc = leasing）</div>
            </div>
            <div style="margin-left:auto;display:inline-flex;gap:8px">
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成退租单 PDF（演示）：含八步附件清单与哈希')">导出退租单</button>
              <button class="btn btn-o btn-s" onclick="exitToast('✓ 取消退租须填原因，lc 回退至 leasing（演示）')">取消退租</button>
            </div>
          </div>
          <div class="badbar">违约清退：欠租经 M1（函件）→ M2（约谈）→ M3（＞30 日）催收无效后由法务接管；路径 催告 → 解除 → 诉讼 → 执行；<b>严禁断水断电 / 换锁 / 留置财物</b>，全程留痕。</div>
        <div class="steps" id="steps-breach">
            <div class="st done pick" onclick="exitStep('breach',1)" style="border-color: transparent;"><span class="c">1</span><div>受理立案</div></div>
            <div class="st done pick" onclick="exitStep('breach',2)" style="border-color: transparent;"><span class="c">2</span><div>费用测算</div></div>
            <div class="st cur pick sel" onclick="exitStep('breach',3)" style="border-color: transparent;"><span class="c">3</span><div>协商签署</div></div>
            <div class="st pick" onclick="exitStep('breach',4)" style="border-color: transparent;"><span class="c">4</span><div>现场验收</div></div>
            <div class="st pick" onclick="exitStep('breach',5)" style="border-color: transparent;"><span class="c">5</span><div>费用结清</div></div>
            <div class="st pick" onclick="exitStep('breach',6)" style="border-color: transparent;"><span class="c">6</span><div>押金处理</div></div>
            <div class="st pick" onclick="exitStep('breach',7)" style="border-color: transparent;"><span class="c">7</span><div>房屋交还</div></div>
            <div class="st pick" onclick="exitStep('breach',8)" style="border-color: transparent;"><span class="c">8</span><div>归档释放</div></div>
          </div>
      <div class="stp-wrap" id="stp-breach">
        <div class="stp-note">👇 点击上方步骤条（或下方「八步清单」任一行）查看该步骤的完整办理界面；已完成步骤<b>只读</b>（仅可回退，须审批），八步<b>不可跳过</b>，未开始步骤的操作按钮一律置灰。</div>
      <div class="stp-pane" data-step="1" id="stp-breach-1">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 1 步 · 受理立案 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：退租申请单；确认合同生命周期可退、无进行中变更 ｜ 完成时间：2026-09-28 08:40 ｜ 附件：催告书 + 立案单</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 1 步「受理立案」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 1 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>退租申请 · 受理登记</h3>
      <div class="dl">
        <span class="dt">退租单号</span><span class="dv mono">EX-202X-014</span>
        <span class="dt">关联合同</span><span class="dv mono">202X-027</span><span class="badge b-bad">欠租 M3</span>
        <span class="dt">承租人</span><span class="dv mono">客户B（T-000002）</span><span class="badge b-bad">C 级</span>
        <span class="dt">房源 / 面积</span><span class="dv mono">3|A|1008 · 210 ㎡</span>
        <span class="dt">申请渠道</span><span class="dv mono">出租方发起（欠租 M3 催收无效，法务接管）</span><span class="badge b-bad">出租方发起</span>
        <span class="dt">申请人 / 联系电话</span><span class="dv mono">李招商（招商）· 协同法务 / 139****1111</span>
        <span class="dt">退租原因</span><span class="dv mono">欠租 4 期，M1–M3 催收无效</span>
        <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-09-28 / 2026-10-31</span><span class="badge b-bad">逾期未腾退</span>
        <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2028-04-30 / 17.9 个月</span>
        <span class="dt">备注</span><span class="dv mono">催收路径 M1 函件 → M2 约谈 → M3（＞30 日）无效后移交法务，已诉讼立案。</span>
      </div>
      
      </div>
      <div class="card">
        <h3>立案校验（闸门一）</h3>
      <div class="ckr"><span>合同生命周期可退</span><span class="mono" style="color:#5b6673">leasing → vacating</span><span class="badge b-ok">允许</span></div>
      <div class="ckr"><span>无进行中变更单</span><span class="mono" style="color:#5b6673">无在办变更</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>无重复在办退租单</span><span class="mono" style="color:#5b6673">按 202X-027 幂等校验</span><span class="badge b-ok">通过</span></div>
      <div class="ckr"><span>房源可释放校验</span><span class="mono" style="color:#5b6673">1008 涉诉锁定，禁止预订 / 拆分</span><span class="badge b-bad">锁定</span></div>
      <div class="ckr"><span>提前通知期</span><span class="mono" style="color:#5b6673">不适用（法定 / 约定解除）</span><span class="badge b-bad">逾期未腾退</span></div>
      <div class="ckr"><span>prev_lc 留存</span><span class="mono" style="color:#5b6673">prev_lc = leasing</span><span class="badge b-ok">已留存</span></div>
      <div class="ckr"><span>发起主体校验</span><span class="mono" style="color:#5b6673">解除权来源于合同约定 + 法定解除（民法典 722 条）</span><span class="badge b-ok">通过</span></div>
      <div class="badbar">⚠ 已于 <b>2026-09-28 08:40</b> 立案：欠租 4 期、M1–M3 催收无效后移交法务，leasing → <b>vacating</b>，房源<b>涉诉锁定</b>。</div>
      <div class="stp-note">立案后：lc 由 <b>leasing</b> 转 <b>vacating</b>，prev_lc 留存用于取消退租时回退；房源仍计「已租」面积，禁止直接投放。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="2" id="stp-breach-2">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 2 步 · 费用测算 <span class="badge b-ok">已完成</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算测算表（欠费 / 违约金 / 追回 / 占用费） ｜ 完成时间：2026-10-08 10:15 ｜ 附件：结算测算表 v1</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 打开第 2 步「费用测算」附件（演示）：原件扫描 + 哈希比对通过')">查看附件</button>
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 回退须填原因并审批，流程日志只增不改（演示）')"><span class="lk">🔒</span>回退该步</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已生成第 2 步组合凭证（演示）')">打印组合凭证</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用测算 · 参数与明细</h3>
      <div class="dl">
        <span class="dt">结算基准日</span><span class="dv mono">实际腾退日（待强制执行）</span>
        <span class="dt">合同月租金</span><span class="dv mono">¥18,120.00</span>
        <span class="dt">成交单价</span><span class="dv mono">¥2.88 / ㎡ / 天</span>
        <span class="dt">押金</span><span class="dv mono">36,240.00（押二）</span>
        <span class="dt">已享免租</span><span class="dv mono">90 天（已履行完毕）</span>
        <span class="dt">剩余租期</span><span class="dv mono">17.9 个月</span>
        <span class="dt">违约金口径</span><span class="dv mono">违约清退违约金 3 个月租金（合同第 12.4 条）</span>
        <span class="dt">免租追回口径</span><span class="dv mono">免租按未履行比例追回</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th></tr></thead>
      <tbody>
      <tr><td>欠租（2026-07 ~ 2026-10，4 期）</td><td><span class="mono">¥72,480.00</span></td></tr>
      <tr><td>滞纳金（0.05% / 日，加权计）</td><td><span class="mono">¥3,624.00</span></td></tr>
      <tr><td>违约清退违约金（3 个月租金）</td><td><span class="mono">¥54,360.00</span></td></tr>
      <tr><td>优惠追回（免租按未履行比例）</td><td><span class="mono">¥27,180.00</span></td></tr>
      <tr><td>占用费（1.5 × 日租金 × 逾期 20 天）</td><td><span class="mono">¥17,871.90</span></td></tr>
      <tr><td>水电 / 物业（抄表至实际腾退日）</td><td><span class="mono">¥2,180.00</span></td></tr>
      <tr><td><span style="font-weight:700">抵扣合计</span></td><td><span class="mono" style="font-weight:700">¥177,695.90</span></td></tr>
      <tr><td>押金（押二）</td><td><span class="mono">−36,240.00</span></td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>测算口径校验与引用</h3>
      <div class="ckr"><span>滞纳金口径</span><span class="mono" style="color:#5b6673">0.05% / 日（欠租 4 期加权计）</span><span class="badge b-info">引用合同</span></div>
      <div class="ckr"><span>占用费口径</span><span class="mono" style="color:#5b6673">1.5 × 日租金 × 逾期 20 天</span><span class="badge b-bad">追偿中</span></div>
      <div class="ckr"><span>不可扣项</span><span class="mono" style="color:#5b6673">自然折旧 / 无读数费用</span><span class="badge b-gray">已排除</span></div>
      <div class="ckr"><span>抵扣顺序</span><span class="mono" style="color:#5b6673">费用 → 违约金 → 租金 → 损害赔偿</span><span class="badge b-info">合同固化</span></div>
      <div class="ckr"><span>测算版本</span><span class="mono" style="color:#5b6673">CA-202X-014</span><span class="badge b-info">v1</span></div>
      <div class="ckr"><span>金额勾稽</span><span class="mono" style="color:#5b6673">明细合计 = 抵扣合计 ¥177,695.90</span><span class="badge b-ok">一致</span></div>
      <div class="badbar">测算结论：抵扣合计 <b>¥177,695.90</b>，押金（押二）−¥36,240.00 → <b>应补缴 ¥141,455.90</b>（移交法务追偿，已立案）。</div>
      <div class="stp-note">测算表一经引用即<b>冻结</b>，后续以账单形式落库；调整须<b>新增版本</b>（差额与原因写入 compareAtoB 留痕），历史账单不追溯。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane on" data-step="3" id="stp-breach-3">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 3 步 · 协商签署 <span class="badge b-warn">进行中</span></div>
        <div class="stp-sub">责任人 招商 ｜ 交付物 / 校验：终止协议 / 到期确认书 / 解除通知书（扫描件 + 哈希） ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 已暂存第 3 步「协商签署」草稿（演示）')">保存草稿</button>
        <button class="btn btn-p btn-s" onclick="exitToast('✓ 第 3 步「协商签署」已登记并留痕，自动流转至 第 4 步「现场验收」（演示）')">提交并流转 · 第 4 步「现场验收」</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>协商签署 · 文件要素</h3>
      <div class="dl">
        <span class="dt">文件类型</span><span class="dv mono">解除通知书（单方解除，承租方未签认）</span><span class="badge b-bad">单方解除</span>
        <span class="dt">终止 / 到期日</span><span class="dv mono">2026-10-15（解除通知送达日）</span>
        <span class="dt">违约金约定</span><span class="dv mono">3 个月租金 ¥54,360.00 + 全额追偿</span>
        <span class="dt">押金处置约定</span><span class="dv mono">押金全额抵扣，涉诉期间处置冻结</span>
        <span class="dt">房屋恢复要求</span><span class="dv mono">待腾退后核定</span>
        <span class="dt">是否放弃追偿</span><span class="dv mono">否（全额追偿并移交法务）</span>
        <span class="dt">签署方式</span><span class="dv mono">单方签署 + EMS 送达</span>
        <span class="dt">送达方式</span><span class="dv mono">EMS 送达 + 回证归档</span>
        <span class="dt">双方法定主体</span><span class="dv mono">客户B ↔ 出租方（法务代行）</span>
      </div>
      
      </div>
      <div class="card">
        <h3>签署 / 送达留痕</h3>
      <div class="ckr"><span>我方用印</span><span class="mono" style="color:#5b6673">2026-10-14</span><span class="badge b-ok">已完成</span></div>
      <div class="ckr"><span>承租方签署</span><span class="mono" style="color:#5b6673">拒绝签认</span><span class="badge b-bad">未签</span></div>
      <div class="ckr"><span>EMS 送达回证</span><span class="mono" style="color:#5b6673">2026-10-15 已签收</span><span class="badge b-ok">已归档</span></div>
      <div class="ckr"><span>解除效力</span><span class="mono" style="color:#5b6673">送达即生效（约定解除权）</span><span class="badge b-ok">已生效</span></div>
      <div class="badbar">承租方拒签：解除通知已于 <b>2026-10-15</b> EMS 送达并生效（约定解除权 15 日异议期已过），按法定解除进入强制腾退排期。</div>
      <div class="stp-note">扫描件须登记<b>原文哈希</b>，哈希一经写入不可改写；承租人拒签不影响解除效力；送达回证与异议期计算须并入第 8 步归档清单。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="4" id="stp-breach-4">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 4 步 · 现场验收 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：退租验收单 + 影像；对照交付标准书逐项核对 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 3 步「协商签署」完成后才能开始第 4 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 现场验收</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 4 步「现场验收」需提交：退租验收单 + 影像；对照交付标准书逐项核对（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>现场验收 · 逐项核对（对照交付标准书）</h3>
      <table class="tb">
      <thead><tr><th>验收项</th><th>交付标准</th><th>现场状态</th><th>核定</th></tr></thead>
      <tbody>
      <tr><td>墙面 / 涂料</td><td>无明显污损、钉痕</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>地面 / 地毯</td><td>允许自然磨损</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>天花 / 灯具</td><td>灯具齐全可用</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>空调 VRV 2 台</td><td>可正常制冷 / 制热</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>消防（烟感 7 / 喷淋）</td><td>不得移位、封堵</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>弱电点位</td><td>恢复交付时数量</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>门窗 / 玻璃</td><td>无破损</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      <tr><td>洁具 / 茶水间</td><td>无堵塞、无破损</td><td><span class="badge b-gray">未验收</span></td><td>待腾退后补做</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>验收结论与影像</h3>
      <div class="ckr"><span>影像留痕</span><span class="mono" style="color:#5b6673">—（承租方未配合，待强制腾退时执法记录替代）</span><span class="badge b-ok">已归档</span></div>
      <div class="ckr"><span>水电表止码</span><span class="mono" style="color:#5b6673">—（无法入户抄表，按最后一次读数估算）</span><span class="badge b-ok">双方签认</span></div>
      <div class="ckr"><span>缺损估价</span><span class="mono" style="color:#5b6673">待核定</span><span class="badge b-bad">未验收</span></div>
      <div class="ckr"><span>双人见证</span><span class="mono" style="color:#5b6673">待法院强制执行时双人见证</span><span class="badge b-bad">待执行</span></div>
      <div class="badbar">⚠ 承租方占用房屋、<b>未配合验收</b>：须在强制腾退执行时由法院 / 公证 + 双人见证补做验收，全程留影像。</div>
      <div class="stp-note">强制腾退须由<b>法院执行或公证</b>进行；<b>严禁断水断电 / 换锁 / 留置财物</b>，所有物品清点后提存并公告 30 日。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="5" id="stp-breach-5">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 5 步 · 费用结清 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：结算单；水电物业抄表结算到交还日；双方签认 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 4 步「现场验收」完成后才能开始第 5 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 费用结清</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 5 步「费用结清」需提交：结算单；水电物业抄表结算到交还日；双方签认（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>费用结清 · 账单结清明细</h3>
      <table class="tb">
      <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
      <tbody>
      <tr><td>房租（2026-07 ~ 2026-10）</td><td>¥72,480.00</td><td>2026-07~10</td><td><span class="badge b-bad">逾期未付</span></td><td>押金抵扣 + 追偿</td></tr>
      <tr><td>滞纳金（0.05% / 日）</td><td>¥3,624.00</td><td>—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
      <tr><td>水电（抄表 2026-10-31）</td><td>¥2,180.00</td><td>2026-10</td><td><span class="badge b-warn">挂账</span></td><td>追偿</td></tr>
      <tr><td>违约清退违约金</td><td>¥54,360.00</td><td>—</td><td><span class="badge b-warn">待确认</span></td><td>押金抵扣 + 追偿</td></tr>
      <tr><td>免租追回</td><td>¥27,180.00</td><td>—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
      <tr><td>占用费（逾期 20 天）</td><td>¥17,871.90</td><td>—</td><td><span class="badge b-bad">追偿中</span></td><td>移交法务</td></tr>
      </tbody>
      </table>
      <div class="stp-note">应抵扣合计 <b>¥177,695.90</b>（无正常计收的已结清部分）。<br>押金 ¥36,240.00（押二）｜ 冲抵 ¥36,240.00 ｜ <b>应补缴 ¥141,455.90</b></div>
      
      </div>
      <div class="card">
        <h3>结清操作与签认</h3>
      <div class="ckr"><span>结清方式</span><span class="mono" style="color:#5b6673">押金抵扣 + 法务追偿（含强制执行）</span><span class="badge b-bad">追偿中</span></div>
      <div class="ckr"><span>正常计收部分</span><span class="mono" style="color:#5b6673">¥0.00</span><span class="badge b-ok">已核销</span></div>
      <div class="ckr"><span>应抵扣部分</span><span class="mono" style="color:#5b6673">¥177,695.90</span><span class="badge b-warn">待签认</span></div>
      <div class="ckr"><span>双方签认</span><span class="mono" style="color:#5b6673">承租方拒签，以送达回证为准</span><span class="badge b-bad">单方结清</span></div>
      <div class="ckr"><span>发票处理</span><span class="mono" style="color:#5b6673">已开票部分红冲处理；追偿金额待执行回款后开票</span><span class="badge b-info">按实开票</span></div>
      <div class="badbar">存在「追偿中 / 挂账」科目：本步<b>不可标记完成</b>，第 6 步押金处理同步冻结，直至判决或和解回款。</div>
      <div class="stp-note">结清顺序恒为「<b>费用 → 违约金 → 租金 → 损害赔偿</b>」；一份合同的押金只能在该合同的账单范围内抵扣，禁止跨合同冲抵。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="6" id="stp-breach-6">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 6 步 · 押金处理 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 财务 ｜ 交付物 / 校验：押金结算单 + 退款凭证；7–15 个工作日退还倒计时 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 5 步「费用结清」完成后才能开始第 6 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 押金处理</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 6 步「押金处理」需提交：押金结算单 + 退款凭证；7–15 个工作日退还倒计时（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>押金台账 · 抵扣明细</h3>
      <div class="dl">
        <span class="dt">押金金额</span><span class="dv mono">¥36,240.00（押二）</span>
        <span class="dt">收取形式</span><span class="dv mono">银行转账</span>
        <span class="dt">收款日 / 账户</span><span class="dv mono">2020-03-20 ／ 尾号 9027</span>
        <span class="dt">利息约定</span><span class="dv mono">不计息（合同第 5.2 条）</span>
      </div>
      <div style="height:10px"></div><table class="tb">
      <thead><tr><th>抵扣项目</th><th class="num">金额</th><th>依据</th></tr></thead>
      <tbody>
      <tr><td>欠租本金</td><td><span class="mono">¥72,480.00</span></td><td>账单 + 催收记录</td></tr>
      <tr><td>违约金</td><td><span class="mono">¥54,360.00</span></td><td>解除通知 + 合同第 12.4 条</td></tr>
      <tr><td>占用费</td><td><span class="mono">¥17,871.90</span></td><td>逾期 20 天 × 1.5 日租金</td></tr>
      <tr><td><span style="font-weight:700">押金结余</span></td><td><span class="mono" style="font-weight:700">−¥141,455.90</span></td><td>不足额，移交法务追偿</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>退款执行与倒计时</h3>
      <div class="ckr"><span>退款对象校验</span><span class="mono" style="color:#5b6673">户名须与承租人一致</span><span class="badge b-bad">冻结</span></div>
      <div class="ckr"><span>退款路径</span><span class="mono" style="color:#5b6673">（涉诉冻结，暂不退款）</span><span class="badge b-bad">已冻结</span></div>
      <div class="ckr"><span>审核流</span><span class="mono" style="color:#5b6673">财务制单 → 主管复核 → 出款</span><span class="badge b-bad">中止</span></div>
      <div class="ckr"><span>退还倒计时</span><span class="mono" style="color:#5b6673">已中止：涉诉未结，押金处置冻结</span><span class="badge b-bad">已冻结</span></div>
      <div class="ckr"><span>涉诉 / 争议校验</span><span class="mono" style="color:#5b6673">诉讼进行中（2026-10-22 立案）</span><span class="badge b-bad">冻结</span></div>
      <div class="badbar">⚠ 押金处置<b>已冻结</b>：涉诉未结期间不得退还任何押金利息或本金；判决生效后再按执行结果解冻并重新结算。</div>
      <div class="stp-note">退款必须退回<b>原缴款账户</b>；确需改其他账户的，须承租方出具书面退款授权书（盖章 + 法人签字）并归档，否则一律原路径退回。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="7" id="stp-breach-7">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 7 步 · 房屋交还 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 物业 ｜ 交付物 / 校验：钥匙 / 门禁 / 车位回收记录 + 遗留物处置 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 6 步「押金处理」完成后才能开始第 7 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 房屋交还</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 7 步「房屋交还」需提交：钥匙 / 门禁 / 车位回收记录 + 遗留物处置（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>钥匙 / 权限回收清单</h3>
      <table class="tb">
      <thead><tr><th>物品</th><th style="width:66px">应交</th><th style="width:66px">实收</th><th style="width:96px">状态</th><th>回收人 / 时间</th></tr></thead>
      <tbody>
      <tr><td>钥匙 0 把</td><td>2</td><td>0</td><td><span class="badge b-bad">未回收</span></td><td>待强制执行</td></tr>
      <tr><td>门禁卡 2 张</td><td>2</td><td>0</td><td><span class="badge b-bad">待强制注销</span></td><td>行政挂起</td></tr>
      <tr><td>停车位 1 个</td><td>1</td><td>0</td><td><span class="badge b-warn">待注销</span></td><td>待第 7 步办理</td></tr>
      <tr><td>遗留财物清点</td><td>待执法</td><td>—</td><td><span class="badge b-bad">待提存</span></td><td>须法院 / 公证见证</td></tr>
      </tbody>
      </table>
      
      </div>
      <div class="card">
        <h3>交还确认与遗留物处置</h3>
      <div class="ckr"><span>实际交还日</span><span class="mono" style="color:#5b6673">—（强制执行中）</span><span class="badge b-bad">被占用</span></div>
      <div class="ckr"><span>双方见证</span><span class="mono" style="color:#5b6673">法院执行 + 公证 + 双人见证</span><span class="badge b-bad">待执行</span></div>
      <div class="ckr"><span>水电止码</span><span class="mono" style="color:#5b6673">—（无法入户，按末次读数估算）</span><span class="badge b-bad">不可用</span></div>
      <div class="ckr"><span>遗留物品</span><span class="mono" style="color:#5b6673">屋内存留财物（待提存 + 公告 30 日）</span><span class="badge b-bad">待提存</span></div>
      <div class="ckr"><span>门禁注销回执</span><span class="mono" style="color:#5b6673">门禁强制注销工单待执行</span><span class="badge b-bad">待执行</span></div>
      <div class="badbar">⚠ 房屋仍被占用：钥匙未回收、遗留物未提存。涉诉期间房源<b>锁定不外租</b>（禁止预订 / 拆分），须待强制执行后按法院笔录登记交还。</div>
      <div class="stp-note">遗留物品处置：公告 <b>30 日</b> → 提存 / 拍卖抵债，<b>严禁断水断电 / 换锁 / 留置财物</b>；全部动作须双人见证并留存影像。交还完成仅改物管闸口，房源面积释放仍以第 8 步为准。</div>
      
      </div>
    </div>
      </div>
      <div class="stp-pane" data-step="8" id="stp-breach-8">
    <div class="stp-head">
      <div>
        <div class="stp-title">第 8 步 · 归档释放 <span class="badge b-gray">未开始</span></div>
        <div class="stp-sub">责任人 管理员 ｜ 交付物 / 校验：退租完结确认书；房间转空置；档案齐全才允许重新投放 ｜ 完成时间：— ｜ 附件：—</div>
      </div>
      <div class="stp-acts">
        <div class="btn btn-g btn-lock btn-s" onclick="exitToast('✓ 阻断（演示）：前置第 7 步「房屋交还」完成后才能开始第 8 步，八步不可跳过')"><span class="lk">🔒</span>开始办理 · 归档释放</div>
        <button class="btn btn-o btn-s" onclick="exitToast('✓ 第 8 步「归档释放」需提交：退租完结确认书；房间转空置；档案齐全才允许重新投放（演示）')">查看要求</button>
      </div>
    </div>

    <div class="grid2o" style="margin-top:12px">
      <div class="card">
        <h3>归档清单 · 八步附件齐全校验</h3>
      <table class="tb">
      <thead><tr><th style="width:34px">步</th><th style="width:100px">名称</th><th>应附文件</th><th style="width:92px">齐全</th></tr></thead>
      <tbody>
      <tr><td>1</td><td>受理立案</td><td>催告书 + 立案单</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>2</td><td>费用测算</td><td>结算测算表 v1</td><td><span class="badge b-ok">齐全</span></td></tr>
      <tr><td>3</td><td>协商签署</td><td>解除通知 + EMS 回证</td><td><span class="badge b-warn">缺回证扫描</span></td></tr>
      <tr><td>4</td><td>现场验收</td><td>验收单 + 影像</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>5</td><td>费用结清</td><td>结算单</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>6</td><td>押金处理</td><td>押金结算单</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>7</td><td>房屋交还</td><td>钥匙 / 门禁 / 财物提存记录</td><td><span class="badge b-bad">缺</span></td></tr>
      <tr><td>8</td><td>归档释放</td><td>退租完结确认书 + 判决文书</td><td><span class="badge b-gray">待生成</span></td></tr>
      </tbody>
      </table>
      <div class="stp-note">缺件 5 项；且<b>存在涉诉未结</b>，即使附件补齐也不得释放面积，须待判决执行完毕后另行裁定。</div>
      
      </div>
      <div class="card">
        <h3>释放确认（闸门三）</h3>
      <div class="ckr"><span>八步进度</span><span class="mono" style="color:#5b6673">第 2 / 8 步完成（当前第 3 步「协商签署」）</span><span class="badge b-bad">进行中</span></div>
      <div class="ckr"><span>未结金额</span><span class="mono" style="color:#5b6673">应补缴 ¥141,455.90（诉讼追偿中）</span><span class="badge b-bad">未结</span></div>
      <div class="ckr"><span>附件完整性</span><span class="mono" style="color:#5b6673">缺 5 项</span><span class="badge b-bad">不满足</span></div>
      <div class="ckr"><span>涉诉 / 争议</span><span class="mono" style="color:#5b6673">诉讼进行中（2026-10-22 立案）</span><span class="badge b-bad">禁止释放</span></div>
      <div class="ckr"><span>面积释放前置</span><span class="mono" style="color:#5b6673">完结确认 → 房源转空置</span><span class="badge b-info">待触发</span></div>
      <div class="badbar">释放前置未满足：<b>还差第 3–8 步</b>，且押金处置因涉诉冻结、面积不可释放。</div>
      <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 3–8 步未完成，且涉诉未结，面积须待判决执行完毕后方可释放')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
      <div class="stp-note">确认后：房源状态转「<b>空置</b>」、面积计入可招租、退租档案归档七天后可借阅；未确认前房源状态保持「退租中」且<b>禁止重新投放</b>。</div>
      
      </div>
    </div>
      </div>
      </div>
          <div class="grid2o" style="margin-top:14px">
            <div class="card">
              <h3>结算测算（违约清退场景）</h3>
            <table class="tb">
              <tbody>
                <tr><td>欠租（2026-07 ~ 2026-10，4 期）</td><td class="num mono">¥72,480.00</td></tr>
                <tr><td>滞纳金（0.05% / 日，加权计）</td><td class="num mono">¥3,624.00</td></tr>
                <tr><td>违约清退违约金（3 个月租金）</td><td class="num mono">¥54,360.00</td></tr>
                <tr><td>优惠追回（免租按未履行比例）</td><td class="num mono">¥27,180.00</td></tr>
                <tr><td>占用费（1.5 × 日租金 × 逾期 20 天）</td><td class="num mono">¥17,871.90</td></tr>
                <tr><td>水电 / 物业（抄表至实际腾退日）</td><td class="num mono">¥2,180.00</td></tr>
                <tr><td style="font-weight:700">抵扣合计</td><td class="num mono" style="font-weight:700">¥177,695.90</td></tr>
                <tr><td>押金（押二）</td><td class="num mono">−¥36,240.00</td></tr>
              </tbody>
            </table>
              <div class="badbar" style="margin-top:10px">押金不足：应补缴 ¥141,455.90（移交法务追偿，已立案）</div>
              <div style="font-size:11.5px;color:#8a96ad;line-height:1.9;margin-top:10px">
                抵扣顺序（合同固化）：费用 → 违约金 → 租金 → 损害赔偿<br>
                追回依据：补充协议约定的追回系数与基数；不可扣：自然折旧、无读数费用<br>
                法律路径：催告书（2026-09-28）→ 解除通知（2026-10-15）→ 诉讼立案（2026-10-22）→ 执行（待判决）
              </div>
            </div>
          <div class="card">
            <h3>房间释放 / 交还</h3>
            <div class="dl">
              <span class="dt">房源</span><span class="dv mono">3|A|1008</span>
              <span class="dt">当前状态</span><span class="dv mono">退租中 · 涉诉锁定</span><span class="badge b-bad">禁止外租</span>
              <span class="dt">面积（可恢复招租）</span><span class="dv mono">210 ㎡（待腾退）</span>
              <span class="dt">实际交还日</span><span class="dv mono">—（强制执行中）</span><span class="badge b-bad">被占用</span>
              <span class="dt">拆除 / 恢复要求</span><span class="dv mono">待腾退后核定</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;font-weight:700;margin-bottom:6px">钥匙 / 权限回收清单</div>
            <div style="font-size:12px;line-height:2;color:#5b6673">
              · 钥匙 0 把　<span class="badge b-bad">未回收</span><br>
              · 门禁卡 2 张　<span class="badge b-bad">待强制注销</span><br>
              · 停车位 1 个　<span class="badge b-warn">待注销</span><br>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:12px;color:#5b6673">押金退还倒计时：验收后 7–15 个工作日</div>
            <div style="margin:6px 0 10px"><span class="badge b-bad">已中止：涉诉未结，押金处置冻结</span></div>
            <div class="btn btn-g btn-lock" style="width:100%;text-align:center" onclick="exitToast('✓ 阻断（演示）：还差第 3–8 步未完成，且押金处置因涉诉冻结')"><span class="lk">🔒</span>退租完结确认（闸门三）</div>
            <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">确认后：房源转「空置」，档案归档，恢复可招租；涉诉期间须待判决执行完毕方可释放面积。</div>
          </div>
          </div>
          <div class="grid2" style="margin-top:14px">
          <div class="card">
            <h3>退租明细 · 基本信息</h3>
            <div class="dl">
              <span class="dt">退租单号</span><span class="dv mono">EX-202X-014</span>
              <span class="dt">关联合同</span><span class="dv mono">202X-027</span><span class="badge b-bad">欠租 M3</span>
              <span class="dt">承租人</span><span class="dv mono">客户B（T-000002）</span><span class="badge b-bad">C 级</span>
              <span class="dt">房源 / 面积</span><span class="dv mono">3|A|1008 · 210 ㎡</span>
              <span class="dt">退租场景</span><span class="dv mono">违约清退</span><span class="badge b-bad">出租方发起</span>
              <span class="dt">退租原因</span><span class="dv mono">欠租 4 期，M1–M3 催收无效</span>
              <span class="dt">申请日 / 期望交还日</span><span class="dv mono">2026-09-28 / 2026-10-31</span><span class="badge b-bad">逾期未腾退</span>
              <span class="dt">合同到期日 / 剩余租期</span><span class="dv mono">2028-04-30 / 17.9 个月</span>
              <span class="dt">发起人 / 联系电话</span><span class="dv mono">李招商（招商）/ 139****1111</span>
              <span class="dt">状态流转</span><span class="dv mono">leasing → vacating</span><span class="badge b-warn">涉诉锁定</span>
              <span class="dt">终止协议</span><span class="dv mono">解除通知已送达（2026-10-15）</span><span class="badge b-bad">诉讼中</span>
            </div>
            <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
            <div style="font-size:11.5px;color:#8a96ad;line-height:1.9">涉诉期间房源<b>锁定不外租</b>（该房源禁止预订 / 拆分）；<b>严禁断水断电 / 换锁 / 留置财物</b>，所有动作须双人见证并留影像。</div>
          </div>
          <div class="card">
            <h3>退租明细 · 账单结清明细</h3>
            <table class="tb">
              <thead><tr><th>科目</th><th class="num">金额</th><th style="width:88px">账期</th><th style="width:88px">状态</th><th style="width:130px">处理方式</th></tr></thead>
              <tbody>
                <tr><td>房租（2026-07 ~ 2026-10）</td><td class="num mono">¥72,480.00</td><td class="mono" style="color:#8a96ad">2026-07~10</td><td><span class="badge b-bad">逾期未付</span></td><td>押金抵扣 + 追偿</td></tr>
                <tr><td>滞纳金（0.05% / 日）</td><td class="num mono">¥3,624.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
                <tr><td>水电（抄表 2026-10-31）</td><td class="num mono">¥2,180.00</td><td class="mono" style="color:#8a96ad">2026-10</td><td><span class="badge b-warn">挂账</span></td><td>追偿</td></tr>
                <tr><td>违约清退违约金</td><td class="num mono">¥54,360.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-warn">待确认</span></td><td>押金抵扣 + 追偿</td></tr>
                <tr><td>免租追回</td><td class="num mono">¥27,180.00</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-warn">待确认</span></td><td>追偿</td></tr>
                <tr><td>占用费（逾期 20 天）</td><td class="num mono">¥17,871.90</td><td class="mono" style="color:#8a96ad">—</td><td><span class="badge b-bad">追偿中</span></td><td>移交法务</td></tr>
              </tbody>
            </table>
            <div style="margin-top:10px;font-size:11.5px;color:#8a96ad;line-height:1.9">应抵扣合计 <b>¥177,695.90</b>（无正常计收的已结清部分）。<br>押金 ¥36,240.00（押二）｜ 冲抵 ¥36,240.00 ｜ <b>应补缴 ¥141,455.90</b></div>
          </div>
          </div>
          <div class="card t" style="margin-top:14px">
            <table class="tb">
              <thead><tr><th style="width:34px">步</th><th style="width:110px">名称</th><th>交付物 / 校验</th><th style="width:90px">状态</th><th style="width:90px">责任人</th><th style="width:150px">完成时间 / 附件</th></tr></thead>
              <tbody>
              <tr style="cursor:pointer" onclick="exitStep('breach',1)"><td>1</td><td>受理立案</td><td>退租申请单；确认合同可退、无进行中变更</td><td><span class="badge b-ok">已完成</span></td><td>招商</td><td class="mono">09-28 08:40 ｜ 催告书 + 立案单</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',2)"><td>2</td><td>费用测算</td><td>结算测算表（欠费 / 违约金 / 追回 / 占用费）</td><td><span class="badge b-ok">已完成</span></td><td>财务</td><td class="mono">10-08 10:15 ｜ 测算表</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',3)"><td style="font-weight:700">3</td><td style="font-weight:700">协商签署</td><td>终止协议 / 退租确认书（扫描件 + 哈希）</td><td><span class="badge b-warn">进行中</span></td><td>招商</td><td class="mono">解除通知已送达，待承租方签认…</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',4)"><td>4</td><td>现场验收</td><td>退租验收单 + 影像；对照交付标准书逐项核对</td><td><span class="badge b-gray">未开始</span></td><td>物业</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',5)"><td>5</td><td>费用结清</td><td>结算单；水电物业抄表结算到交还日；双方签认</td><td><span class="badge b-gray">未开始</span></td><td>财务</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',6)"><td>6</td><td>押金处理</td><td>押金结算单 + 退款凭证；7–15 个工作日退还倒计时</td><td><span class="badge b-gray">未开始</span></td><td>财务</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',7)"><td>7</td><td>房屋交还</td><td>钥匙 / 门禁 / 车位回收记录</td><td><span class="badge b-gray">未开始</span></td><td>物业</td><td class="mono">—</td></tr>
              <tr style="cursor:pointer" onclick="exitStep('breach',8)"><td>8</td><td>归档释放</td><td>退租完结确认书；房间转空置；档案齐全才允许重新投放</td><td><span class="badge b-gray">未开始</span></td><td>管理员</td><td class="mono">—</td></tr>
              </tbody>
            </table>
          </div>
          <div class="hint">当前待办：第 3 步「协商签署」— 解除通知送达回证归档 + 强制腾退排期（法务）｜ 流程日志：10-22 诉讼立案（法务）｜ 10-15 解除通知送达（EMS 回证）。法律路径时间线：催告 09-28 → 解除 10-15 → 立案 10-22 → 执行 待判决。</div>
        </div>
        </div>
      </div>

    </div>
  </div>
    <p class="cap"><b>交互说明：</b>页头 chips 切换三张退租单（<b>每个场景一套完整界面</b>：单据头 + 场景校验条 + 八步进度 + 结算测算 + 房间释放 + 退租明细 + 八步清单 + 待办日志）。<b>退租明细</b>左侧为基本信息（退租单号 / 合同 / 承租人 / 房源 / 场景 / 退租原因 / 申请日·期望交还日·合同到期日 / 状态流转 / 终止协议），右侧为账单结清明细（科目 / 金额 / 账期 / 状态 / 处理方式 + 押金冲抵与应退应补），与上方结算测算同一套数字。八步进度条<b>每一步都有一套办理界面</b>（受理登记 / 测算参数 / 协议要素 / 验收逐项 / 结清明细 / 押金台账 / 回收清单 / 归档校验：左侧为该步作业表单与明细，右侧为校验项·状态条·附件与操作），已完成的步骤只读并可回看附件，完结确认在八步齐备前置灰（<b>本页三张单均未齐备</b>，点击提示还差哪几步）；取消退租需填原因，lc 回退 prev_lc；完结后自动触发：佣金冲回提示、房源转空置、押金退还倒计时提醒；违约清退场景额外展示法律路径时间线并锁定房源不外租。</p>
</section>
</template>
