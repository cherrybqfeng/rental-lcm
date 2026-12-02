<template>
<div v-pre style="display:contents">
<div class="modal-mask" id="tenantModal" onclick="if(event.target===this)closeTenantModal()">
  <div class="modal">
    <div class="m-head">
      <span class="t">新建客户</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">公司必填信用代码 · 个人必填证件 · 证件号脱敏存储</span>
      <span class="x" onclick="closeTenantModal()">✕</span>
    </div>
    <div class="m-body">
      <div class="f-sec"><span class="no">1</span>基本信息</div>
      <div class="f-grid">
        <div><label>客户名称<span class="req">*</span></label><input placeholder="与营业执照 / 身份证件一致，如：××科技有限公司"></div>
        <div><label>客户编号（自动）</label><input value="T-00295" readonly=""></div>
        <div><label>客户类型<span class="req">*</span></label>
          <select><option>公司</option><option>个人</option></select></div>
        <div><label>所属行业</label>
          <select><option>软件和信息技术服务业</option><option>批发和零售业</option><option>餐饮 / 食品</option><option>建筑 / 工程</option><option>其他</option></select></div>
        <div><label>获客渠道</label>
          <select><option>直客</option><option>中介A（A-023 · 中介）</option><option>中介B（A-011 · 中介）</option><option>老客户推荐</option></select></div>
        <div><label>主要联系人</label><input placeholder="如：李经理"></div>
        <div><label>联系电话<span class="req">*</span></label><input placeholder="手机或固话"></div>
        <div><label>电子邮箱</label><input placeholder="账单与催告函送达地址"></div>
      </div>
      <div class="f-sec"><span class="no">2</span>主体与证件（公司填信用代码，个人填证件）</div>
      <div class="f-grid">
        <div><label>统一社会信用代码（公司必填）</label><input placeholder="18 位，如 91310***********"></div>
        <div><label>法定代表人</label><input placeholder="与营业执照一致"></div>
        <div><label>证件类型（个人必填）</label>
          <select><option>身份证</option><option>护照</option><option>港澳通行证</option><option>台胞证</option><option>其他</option></select></div>
        <div><label>证件号码（个人必填）</label><input placeholder="脱敏存储，如 3101***********X"></div>
        <div><label>证件有效期起</label><input placeholder="YYYY-MM-DD"></div>
        <div><label>证件有效期止</label><input placeholder="YYYY-MM-DD（临期 30 日提醒重采）"></div>
      </div>
      <div class="f-sec"><span class="no">3</span>准入与风险</div>
      <div class="f-grid">
        <div><label>准入结论<span class="req">*</span></label>
          <select><option>未查</option><option>通过</option><option>有条件通过</option><option>拒绝</option></select></div>
        <div><label>信用等级<span class="req">*</span></label>
          <select><option>A</option><option>B</option><option>C</option></select></div>
        <div class="full"><label>黑名单标记</label>
          <div class="chiprow">
            <span class="chip">否（默认）</span><span class="chip">是（强拦截：不得签约）</span>
          </div>
        </div>
        <div class="full"><label>备注</label><input placeholder="≤ 300 字，如特殊付款约定、历史合作情况"></div>
      </div>
      <div class="hint" style="margin-top:14px">校验规则：公司必填统一社会信用代码、个人必填证件类型与号码；准入「未查 / 拒绝」保存后仍可建客户但<b>不得进入新建合同选客户步骤</b>；黑名单置「是」后在选客户环节强拦截并提示；联系人（多角色）保存后在客户详情页继续维护。</div>
    </div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closeTenantModal()">取消</button>
      <button class="btn btn-o" onclick="saveTenant(true)">保存并添加联系人</button>
      <button class="btn btn-p" onclick="saveTenant(false)">保存</button>
      <span class="sp">保存后进入客户详情，可继续维护多联系人与合同聚合</span>
    </div>
  </div>
</div>
<div class="toast" id="tenantToast">✓ 客户已保存（演示）——列表与详情联动刷新</div>

<!-- ==================== 收款对账弹层 ==================== -->
<div class="modal-mask" id="reconModal" onclick="if(event.target===this)closeRecon()">
  <div class="modal modal-wide">
    <div class="m-head">
      <span class="t">收款对账</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">系统应收 ↔ 源表到账 · 逐笔勾兑 · 差异未确认不允许月报签收</span>
      <span class="x" onclick="closeRecon()">✕</span>
    </div>
    <div class="m-body">
      <div class="f-sec"><span class="no">1</span>对账条件</div>
      <div class="recon-bar">
        <div class="rb"><label>账期</label><select class="sel"><option>2026-09（本月）</option><option>2026-08</option><option>2026-07</option><option>2026-06</option></select></div>
        <div class="rb"><label>楼栋</label><select class="sel"><option>全部 ▾</option><option>3 号楼</option><option>5 号楼</option></select></div>
        <div class="rb"><label>科目</label><select class="sel"><option>全部 ▾</option><option>房租</option><option>物业费</option><option>押金</option><option>风口费</option><option>税金</option></select></div>
        <div class="rb"><label>收款账户</label><select class="sel"><option>全部 ▾</option><option>中信 9595</option><option>监管 9027</option><option>农商行 7495</option></select></div>
        <button class="btn btn-p" onclick="runRecon()">执行对账</button>
        <button class="btn btn-o">导出差异清单</button>
      </div>

      <div class="f-sec"><span class="no">2</span>双口径汇总（系统台账 vs 源表《台账.xlsx》）</div>
      <div class="r-kpis">
        <div class="kpi"><div class="k">系统应收（账期内到期）</div><div class="v" style="color:var(--brand-dk)">¥1,038,224.17</div><div class="s">208 笔 · 与源表逐分一致</div></div>
        <div class="kpi"><div class="k">源表到账</div><div class="v" style="color:var(--ok)">¥999,825.17</div><div class="s">195 笔 · 含无名款 1 笔</div></div>
        <div class="kpi"><div class="k">已自动匹配</div><div class="v">¥928,391.88</div><div class="s">191 笔 · 匹配率 95.5%</div></div>
        <div class="kpi"><div class="k">待确认差异</div><div class="v" style="color:var(--bad)">¥62,833.29</div><div class="s">2 项 · 明细见下表</div></div>
        <div class="kpi"><div class="k">跨期 / 待认领</div><div class="v" style="color:var(--warn)">¥20,600.00</div><div class="s">跨期 1 项 + 无名款 1 笔</div></div>
      </div>
      <div class="warnbar" style="margin-top:10px">⚠ 对账<b>不平</b>：2 项差异未确认（影响 ¥62,833.29）—— 月报签收已禁用；差异确认 / 调整留痕（操作人 / 时间 / 意见）后方可签收。</div>

      <div class="f-sec"><span class="no">3</span>差异明细（4 项）<span class="tagline">点击「处理」逐项勾兑；确认后行置灰并计入已处理</span></div>
      <div class="diff-filters" id="diffFilters">
        <span class="chip on" data-f="all">全部 4</span><span class="chip" data-f="subject">科目不符 1</span><span class="chip" data-f="amount">金额尾差 1</span><span class="chip" data-f="cross">跨期到账 1</span><span class="chip" data-f="unknown">无名款 1</span>
      </div>
      <table class="tb">
        <thead><tr><th>#</th><th>差异类型</th><th>承租人 / 摘要</th><th>科目</th><th class="num">系统应收</th><th class="num">源表到账</th><th class="num">差异</th><th>建议处理</th><th>操作</th></tr></thead>
        <tbody id="diffBody">
          <tr data-f="subject" class="diff-row">
            <td>1</td><td><span class="badge b-warn">科目不符</span></td>
            <td>晶柏装饰 · <span class="mono">2026-09-18</span><div style="font-size:10.5px;color:#8a96ad">源表记「收款」，未拆房租 / 物业</div></td>
            <td>收款（源表）</td><td class="num">¥60,444.00</td><td class="num">¥60,444.00</td><td class="num">¥0.00</td>
            <td style="font-size:11.5px">拆分为房租 ¥46,944.00 + 物业费 ¥13,500.00</td>
            <td><button class="btn btn-p btn-s" onclick="reconFix(this,'subject')">确认拆分</button></td>
          </tr>
          <tr data-f="amount" class="diff-row">
            <td>2</td><td><span class="badge b-bad">金额尾差</span></td>
            <td>拾禾商贸 · <span class="mono">2026-09-25</span><div style="font-size:10.5px;color:#8a96ad">到账扣银行手续费 ¥10.71</div></td>
            <td>物业费</td><td class="num">¥2,400.00</td><td class="num">¥2,389.29</td><td class="num" style="color:var(--bad)">¥10.71</td>
            <td style="font-size:11.5px">尾差入财务费用，核销按实收 ¥2,389.29</td>
            <td><button class="btn btn-p btn-s" onclick="reconFix(this,'amount')">确认尾差</button></td>
          </tr>
          <tr data-f="cross" class="diff-row">
            <td>3</td><td><span class="badge b-info">跨期到账</span></td>
            <td>帝弗特家具 · <span class="mono">2026-10-02</span><div style="font-size:10.5px;color:#8a96ad">9 月应收、10 月 2 日到账</div></td>
            <td>房租（第 2 期）</td><td class="num">¥12,000.00</td><td class="num">¥0.00（9 月）</td><td class="num" style="color:var(--warn)">¥12,000.00</td>
            <td style="font-size:11.5px">挂账待 2026-10 账期自动匹配</td>
            <td><button class="btn btn-o btn-s" onclick="reconFix(this,'cross')">挂账跨期</button></td>
          </tr>
          <tr data-f="unknown" class="diff-row">
            <td>4</td><td><span class="badge b-bad">无名款</span></td>
            <td>摘要「兰新生」· <span class="mono">2026-09-29</span><div style="font-size:10.5px;color:#8a96ad">监管账户 9027 转入，无对应应收</div></td>
            <td>—（待认领）</td><td class="num">¥0.00</td><td class="num">¥8,600.00</td><td class="num" style="color:var(--bad)">¥8,600.00</td>
            <td style="font-size:11.5px">认领至合同 / 登记暂存（7 日无认领原路退回）</td>
            <td><button class="btn btn-o btn-s" onclick="reconFix(this,'unknown')">认领登记</button></td>
          </tr>
        </tbody>
      </table>
      <div style="display:flex;padding:9px 10px;border:1px solid var(--line);border-top:none;border-radius:0 0 9px 9px;background:#f7f9fc;font-size:12px;font-weight:700">
        <span style="flex:1">差异合计（已处理 <span id="reconDone">0</span> / 4）</span>
        <span class="mono" style="width:110px;text-align:right;color:var(--bad)">¥83,454.71</span>
        <span style="width:120px"></span>
      </div>

      <div class="f-sec"><span class="no">4</span>历史对账记录</div>
      <table class="tb">
        <thead><tr><th>账期</th><th class="num">系统应收</th><th class="num">源表到账</th><th class="num">差异</th><th>结论</th><th>签收人 / 时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr><td class="mono">2026-08</td><td class="num">¥1,021,540.00</td><td class="num">¥1,021,540.00</td><td class="num">¥0.00</td><td><span class="badge b-ok">平</span></td><td>张财务 · 09-03 09:12</td><td class="lnk">查看</td></tr>
          <tr><td class="mono">2026-07</td><td class="num">¥998,214.50</td><td class="num">¥998,214.50</td><td class="num">¥0.00</td><td><span class="badge b-ok">平</span></td><td>张财务 · 08-02 10:05</td><td class="lnk">查看</td></tr>
          <tr><td class="mono">2026-06</td><td class="num">¥1,044,882.30</td><td class="num">¥1,044,882.30</td><td class="num">¥0.00</td><td><span class="badge b-ok">平</span></td><td>张财务 · 07-02 08:47</td><td class="lnk">查看</td></tr>
          <tr style="background:#fff8ec"><td class="mono">2026-09</td><td class="num">¥1,038,224.17</td><td class="num">¥999,825.17</td><td class="num" style="color:var(--bad)">¥62,833.29</td><td><span class="badge b-warn">不平（当前）</span></td><td>—</td><td class="lnk">处理中</td></tr>
        </tbody>
      </table>
      <div class="hint" style="margin-top:10px">对账口径：以<b>到账日</b>归集（非开票日）；跨期款项挂账不强行匹配；无名款先认领后退回；连续两个月差异为 0 方可签收月报；所有确认动作写 <span class="mono">recon_log</span>（操作人 / 时间 / 意见 / 前后值）。</div>
    </div>
    <div class="m-foot">
      <div class="fld" style="min-width:220px"><label>对账结论</label><select class="sel" id="reconVerdict"><option>不平（存在未确认差异）</option><option>平（差异已全部处理）</option></select></div>
      <button class="btn btn-p" id="reconSignBtn" onclick="signRecon()" style="opacity:.5">签收月报</button>
      <button class="btn btn-o" onclick="closeRecon()">关闭</button>
      <span class="sp">签收后锁定账期，改动须走红冲 + 留痕</span>
    </div>
  </div>
</div>
<div class="toast" id="reconToast">✓ 已处理（演示）</div>
<!-- ==================== 登记 / 编辑收款弹层 ==================== -->
<div class="modal-mask" id="payModal" onclick="if(event.target===this)closePay()">
  <div class="modal modal-wide">
    <div class="m-head">
      <span class="t" id="payTitle">登记收款</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px" id="paySub">登记到账金额并核销对应应收账单 · 一笔记账可拆多笔核销</span>
      <span class="x" onclick="closePay()">✕</span>
    </div>
    <div class="m-body">
      <div class="pay-grid" id="payBody">
        <div id="payLeft">
          <div class="f-sec"><span class="no">1</span>选择合同与待核销账单</div>
          <input class="inp" style="width:100%;margin-bottom:8px" placeholder="搜索合同号 / 承租人…">
          <div class="billbox">
            <div class="bill" data-amt="15200">
              <label><input type="checkbox" checked=""><span class="mono">202X-041</span> 客户C · 第 2 期租金</label>
              <div class="bm">应收 ¥15,200.00 · 未收 ¥15,200.00 · <span style="color:var(--bad)">逾期 22 天</span></div>
            </div>
            <div class="bill" data-amt="5360">
              <label><input type="checkbox"><span class="mono">202X-041</span> 客户C · 2026Q3 物业费</label>
              <div class="bm">应收 ¥5,360.00 · 未收 ¥5,360.00 · 部分核销</div>
            </div>
            <div class="bill" data-amt="19614">
              <label><input type="checkbox"><span class="mono">202X-018</span> 客户A · 第 3 期租金</label>
              <div class="bm">应收 ¥19,614.00 · 未收 ¥0.00 · <span style="color:#8a96ad">已核销（不可选）</span></div>
            </div>
            <div class="bill" data-amt="892.5">
              <label><input type="checkbox"><span class="mono">202X-027</span> 南京VV实业 · 税金（代扣）</label>
              <div class="bm">应收 ¥892.50 · 未收 ¥892.50 · <span style="color:var(--bad)">逾期 63 天</span></div>
            </div>
          </div>
          <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">已核销账单置灰不可选；多选时按到期日先后自动分配金额；分配明细见右侧预览。</div>
        </div>
        <div>
          <div class="f-sec"><span class="no">2</span>收款信息</div>
          <div class="f-grid" style="grid-template-columns:1fr 1fr">
            <div><label>收款日期<span class="req">*</span></label><input id="payDate" value="2026-10-23"></div>
            <div><label>收款金额（元）<span class="req">*</span></label><input id="payAmount" value="15,200.00" oninput="payAlloc()"></div>
            <div><label>收款方式<span class="req">*</span></label>
              <select id="payMethod"><option>银行转账</option><option>支票</option><option>微信支付</option><option>支付宝</option><option>现金</option><option>银行代扣</option></select></div>
            <div><label>收款账户<span class="req">*</span></label>
              <select id="payAccount"><option>中信银行 9595</option><option>监管账户 9027</option><option>农商银行 7495</option></select></div>
            <div><label>银行流水号 / 凭证号</label><input id="payVoucher" placeholder="如 2026102300xxxx"></div>
            <div><label>票据号码（支票）</label><input id="payCheck" placeholder="支票方式必填"></div>
            <div class="full"><label>备注</label><input id="payRemark" placeholder="≤ 200 字，如部分付款协商、手续费约定"></div>
          </div>
          <div class="f-sec"><span class="no">3</span>核销分配预览</div>
          <table class="tb">
            <thead><tr><th>账单</th><th class="num">应收</th><th class="num">本次核销</th><th>核销后</th></tr></thead>
            <tbody id="payAllocBody">
              <tr><td class="mono">202X-041 第 2 期租金</td><td class="num">¥15,200.00</td><td class="num" style="color:var(--ok)">¥15,200.00</td><td><span class="badge b-ok">已核销</span></td></tr>
            </tbody>
          </table>
          <div class="hint" style="margin-top:10px">保存后：该行「已收 / 未收」即时更新并重算账龄；已核销金额超过应收时阻断；登记记录写入 <span class="mono">receipt</span> 与 <span class="mono">audit_log</span>（不可物理删除，红冲留痕）。</div>
        </div>
      </div>
    </div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closePay()">取消</button>
      <button class="btn btn-o" onclick="savePay(true)">保存并继续登记</button>
      <button class="btn btn-p" onclick="savePay(false)">保存</button>
      <span class="sp" id="payFootTip">保存后台账与对账台口径同步刷新</span>
    </div>
  </div>
</div>

<!-- ==================== 导入收款记录弹层 ==================== -->
<div class="modal-mask" id="importModal" onclick="if(event.target===this)closeImport()">
  <div class="modal modal-wide">
    <div class="m-head">
      <span class="t">导入收款记录</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">银行流水 / 源台账批量导入 · 模板列 → 系统字段映射 · 先校验后入库</span>
      <span class="x" onclick="closeImport()">✕</span>
    </div>
    <div class="m-body">
      <div class="f-sec"><span class="no">1</span>选择文件</div>
      <div class="drop" id="dropZone">
        <div style="font-size:26px;margin-bottom:6px">⬆</div>
        <div style="font-size:13px;font-weight:600;margin-bottom:4px">拖拽 .xlsx / .csv 到此处，或</div>
        <button class="btn btn-o btn-s">选择文件</button>
        <div style="font-size:11px;color:#8a96ad;margin-top:8px">支持银行流水导出格式与《台账.xlsx》；单次 ≤ 5,000 行 ｜ <span class="lnk">下载导入模板（xlsx）</span></div>
      </div>
      <div style="display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12px">
        <span class="badge b-ok">已选择</span><span class="mono">2026-10 银行流水_中信9595.xlsx</span>
        <span style="color:#8a96ad">· 128 行 · 486 KB · <span class="lnk">重新选择</span></span>
      </div>

      <div class="f-sec"><span class="no">2</span>字段映射（源列 → 系统字段）</div>
      <table class="tb">
        <thead><tr><th>源列</th><th>映射到系统字段</th><th>必填</th><th>转换规则</th></tr></thead>
        <tbody>
          <tr><td class="mono">A · 交易日期</td><td><select class="sel sel-s"><option>收款日期</option></select></td><td><span class="badge b-bad">是</span></td><td class="mono">YYYY-MM-DD，非法行报错</td></tr>
          <tr><td class="mono">B · 合同号 / 户名</td><td><select class="sel sel-s"><option>承租人（按名称匹配 tenant_base）</option></select></td><td><span class="badge b-bad">是</span></td><td>名称去空格 / 全角半角归一后匹配</td></tr>
          <tr><td class="mono">C · 收入金额</td><td><select class="sel sel-s"><option>收款金额</option></select></td><td><span class="badge b-bad">是</span></td><td>去千分位；负数计入红冲</td></tr>
          <tr><td class="mono">D · 科目摘要</td><td><select class="sel sel-s"><option>科目（房租 / 物业费 / 押金 / 风口费 / 税金）</option></select></td><td><span class="badge b-warn">否</span></td><td>关键词命中词汇表，空值待人工归类</td></tr>
          <tr><td class="mono">E · 银行流水号</td><td><select class="sel sel-s"><option>凭证号（对账键）</option></select></td><td><span class="badge b-warn">否</span></td><td>作为对账台自动匹配键，重复导入去重</td></tr>
          <tr><td class="mono">F · 对方账号</td><td><select class="sel sel-s"><option>收款账户（按尾号识别）</option></select></td><td><span class="badge b-warn">否</span></td><td>尾号 9595 / 9027 / 7495 三账户映射</td></tr>
        </tbody>
      </table>

      <div class="f-sec"><span class="no">3</span>校验预览</div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px">
        <span class="okbar">✓ 128 行可解析 · 合计 ¥486,221.40</span>
        <span class="warnbar">⚠ 2 行错误（不阻塞，可跳过导入）</span>
      </div>
      <table class="tb">
        <thead><tr><th>行号</th><th>问题</th><th>源内容</th><th>处理</th></tr></thead>
        <tbody>
          <tr><td class="mono">47</td><td><span class="badge b-bad">合同号不存在</span></td><td class="mono">202X-099 · 烟台XX贸易</td><td class="lnk">忽略此行</td></tr>
          <tr><td class="mono">89</td><td><span class="badge b-bad">金额非数字</span></td><td class="mono">"12,3O0.00"（字母 O）</td><td class="lnk">忽略此行</td></tr>
        </tbody>
      </table>
      <div class="prog" id="importProg" style="display:none"><div class="bar" id="importBar"></div></div>
      <div id="importResult" style="display:none;margin-top:10px">
        <span class="okbar">✓ 导入完成：成功 126 行 · ¥473,921.40 ｜ 跳过 2 行（可下载错误清单重新修正后导入）</span>
      </div>
      <div class="hint" style="margin-top:10px">导入不直接核销：入库为「待核销到账」，进入对账台与应收账单匹配（凭证号优先、金额 + 户名兜底）；重复流水号自动去重；导入批次号留痕，可整批撤销。</div>
    </div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closeImport()">取消</button>
      <button class="btn btn-p" id="importBtn" onclick="runImport()">开始导入</button>
      <span class="sp">导入后可至「月度对账」执行勾兑</span>
    </div>
  </div>
</div>

<!-- ==================== 财务系统对接预留弹层 ==================== -->
<div class="modal-mask" id="erpModal" onclick="if(event.target===this)closeErp()">
  <div class="modal">
    <div class="m-head">
      <span class="t">财务系统对接</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">接口预留 · 当前未连接</span>
      <span class="x" onclick="closeErp()">✕</span>
    </div>
    <div class="m-body">
      <div class="warnbar">⚠ 尚未连接任何财务系统——以下为接口预留配置，保存后不影响现有台账与对账流程。</div>
      <div class="f-sec"><span class="no">1</span>目标系统</div>
      <div class="chiprow">
        <span class="chip">用友 YonSuite</span><span class="chip">金蝶云星空</span><span class="chip">SAP S/4HANA</span><span class="chip">自建 ERP</span>
      </div>
      <div class="f-sec"><span class="no">2</span>对接方向（可多选）</div>
      <table class="tb">
        <thead><tr><th></th><th>方向</th><th>内容</th><th>触发时机</th></tr></thead>
        <tbody>
          <tr><td><input type="checkbox" checked=""></td><td><b>收款单推送</b>（应收 → ERP）</td><td>登记收款 / 红冲后推送收款单（合同号、科目、金额、账户）</td><td>保存即时</td></tr>
          <tr><td><input type="checkbox" checked=""></td><td><b>到账流水拉取</b>（ERP → 应收）</td><td>拉取银行到账流水进入待核销池，替代手工导入</td><td>每日 02:00 增量</td></tr>
          <tr><td><input type="checkbox"></td><td><b>科目映射同步</b></td><td>房租 / 物业 / 押金 / 风口费 ↔ ERP 会计科目</td><td>手动 + 变更触发</td></tr>
          <tr><td><input type="checkbox"></td><td><b>差异对账回传</b></td><td>对账台四分类差异（科目不符 / 尾差 / 跨期 / 无名款）回传 ERP</td><td>月报签收后</td></tr>
        </tbody>
      </table>
      <div class="f-sec"><span class="no">3</span>接口预留清单（联调时启用）</div>
      <table class="tb">
        <thead><tr><th>方法 / 路径</th><th>用途</th><th>可靠性</th></tr></thead>
        <tbody>
          <tr><td class="mono">POST /api/v1/integrations/erp/receipts</td><td>批量推送收款单（含红冲）</td><td>幂等键 idempotency_key · 失败重试 3 次</td></tr>
          <tr><td class="mono">GET /api/v1/integrations/erp/statements</td><td>拉取银行到账流水（游标分页）</td><td>按银行流水号去重</td></tr>
          <tr><td class="mono">POST /api/v1/integrations/erp/recon</td><td>回传对账差异与结论</td><td>月报签收后一次性</td></tr>
          <tr><td class="mono">POST /webhooks/erp/callback</td><td>ERP 侧处理结果回调（成功 / 失败原因）</td><td>5xx 退避重投 · 死信告警</td></tr>
        </tbody>
      </table>
      <div class="f-sec"><span class="no">4</span>字段映射（预留默认值）</div>
      <table class="tb">
        <thead><tr><th>租赁系统</th><th>↔</th><th>ERP</th></tr></thead>
        <tbody>
          <tr><td class="mono">contract.contract_no</td><td>↔</td><td class="mono">外部订单号 / 项目核算编码</td></tr>
          <tr><td class="mono">receivable.subject</td><td>↔</td><td class="mono">会计科目（房租 / 物业 / 押金…）</td></tr>
          <tr><td class="mono">receipt.account_no</td><td>↔</td><td class="mono">银行账户（中信 9595 / 监管 9027 / 农商行 7495）</td></tr>
        </tbody>
      </table>
    </div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closeErp()">取消</button>
      <button class="btn btn-p" onclick="saveErp()">保存配置（预留）</button>
      <span class="sp">启用联调需在系统管理 → 集成中心授权</span>
    </div>
  </div>
</div>
<div class="toast" id="ledgerToast">✓ 已保存（演示）</div>

<!-- ==================== 房源详情弹层 ==================== -->
<div class="modal-mask" id="unitModal" onclick="if(event.target===this)closeUnit()">
  <div class="modal">
    <div class="m-head">
      <span class="t" id="unitTitle">房源详情</span>
      <span id="unitStatus"></span>
      <span class="x" onclick="closeUnit()">✕</span>
    </div>
    <div class="m-body" id="unitBody"></div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closeUnit()">关闭</button>
      <button class="btn btn-o" onclick="unitToast('编辑房源（演示）')">编辑房源</button>
      <button class="btn btn-o" onclick="unitToast('查看合同台账（演示）')">合同台账</button>
      <span class="sp">面积 / 起止日以合同台账为准</span>
    </div>
  </div>
</div>
<div class="toast" id="unitToast">✓（演示）</div>

<!-- ==================== 收款计划编辑弹层 ==================== -->
<div class="modal-mask" id="planModal" onclick="if(event.target===this)closePlan()">
  <div class="modal">
    <div class="m-head">
      <span class="t" id="planTitle">编辑收款计划 · 第 10 期</span>
      <span style="font-size:11.5px;color:#8a96ad;margin-left:10px">合同 202X-041 · 财务 / 系统管理员可改 · 已核销期次锁定</span>
      <span class="x" onclick="closePlan()">✕</span>
    </div>
    <div class="m-body">
      <div class="f-sec"><span class="no">1</span>本期计划（未核销期次可改）</div>
      <div class="f-grid">
        <div><label>期间起<span class="req">*</span></label><input id="plFrom" value="2026-05-01" oninput="planShift()"></div>
        <div><label>期间止<span class="req">*</span></label><input id="plTo" value="2026-07-31" oninput="planShift()"></div>
        <div><label>应付日<span class="req">*</span></label><input id="plDue" value="2026-05-05" oninput="planShift()"></div>
        <div><label>应收金额（元）<span class="req">*</span></label><input id="plAmount" value="64,873.32" oninput="planShift()"></div>
        <div><label>税率</label><select id="plTax"><option>9%（一般计税）</option><option>5%（简易计税）</option><option>不征税</option></select></div>
        <div><label>收款账户</label><select id="plAccount"><option>银行尾号 …9557</option><option>中信 …9595</option><option>监管 …9027</option></select></div>
        <div class="full"><label>调整原因（必填，写入审计）</label><input id="plReason" placeholder="如：与客户协商延期至开业后、拆分账单、金额更正（须关联补充协议编号）"></div>
      </div>

      <div class="f-sec"><span class="no">2</span>后续期次联动（时间按相同偏移量顺延）</div>
      <div id="planShiftBar" class="okbar" style="margin:0 0 10px">✓ 未改动时间：后续 2 期保持不变</div>
      <table class="tb">
        <thead><tr><th>期次</th><th>原起止</th><th>原应付日</th><th>新起止</th><th>新应付日</th></tr></thead>
        <tbody id="planShiftBody"></tbody>
      </table>

      <div class="f-sec"><span class="no">3</span>校验与留痕</div>
      <div style="font-size:12.5px;line-height:2.1">
        <span class="badge b-ok">✓</span> 已核销期次（1–9）不回改，差异只能进后续期或新变更单<br>
        <span class="badge b-ok">✓</span> 计划合计须 = 合同总额 ¥741,997.68（否则 422 阻断）<br>
        <span class="badge b-info">i</span> 金额改动须关联补充协议编号；无协议不得生效<br>
        <span class="badge b-info">i</span> 保存后写 <span class="mono">receivable</span> 更新 + <span class="mono">audit_log</span>（前后值 / 操作人 / 时间）
      </div>
    </div>
    <div class="m-foot">
      <button class="btn btn-o" onclick="closePlan()">取消</button>
      <button class="btn btn-p" onclick="savePlan()">保存并顺延后续计划</button>
      <span class="sp" id="planFootTip">保存后台账三口径与账龄同步刷新</span>
    </div>
  </div>
</div>
</div>
</template>
