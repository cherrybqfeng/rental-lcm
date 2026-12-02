<template>
<section v-pre class="screen" id="sc-wizard">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/contracts/new</span></div>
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
          <div><h1>新建合同</h1><div class="sub">草稿已自动保存 · 14:32 ｜ 目标：10 分钟开出一份「算得清、让利可控」的合同（成交渠道与佣金结算不在本流程，签署后自动计提）</div></div>
          <div class="acts"><button class="btn btn-o">取消</button></div>
        </div>
        <div class="steps" id="wizSteps">
          <div class="st cur" onclick="wizGo(1)"><span class="c">1</span><div>客户</div></div>
          <div class="st" onclick="wizGo(2)"><span class="c">2</span><div>房源</div></div>
          <div class="st" onclick="wizGo(3)"><span class="c">3</span><div>租期与日期</div></div>
          <div class="st" onclick="wizGo(4)"><span class="c">4</span><div>租金与优惠</div></div>
          <div class="st" onclick="wizGo(5)"><span class="c">5</span><div>确认</div></div>
        </div>
        <div id="wizPanes">

          <!-- ========== 第 1 步 客户 ========== -->
          <div class="wiz-pane on" data-pane="1">
            <div class="grid2o">
              <div class="card t">
                <div style="padding:12px 14px;border-bottom:1px solid var(--line)">
                  <h3 style="margin:0 0 10px">第 1 步 · 选择客户</h3>
                  <div class="filters" style="margin:0">
                    <input class="inp" style="width:190px" placeholder="搜索客户名称 / 联系人 / 信用代码…">
                    <select class="sel"><option>类型：全部 ▾</option><option>公司</option><option>个人</option></select>
                    <select class="sel"><option>等级：全部 ▾</option><option>A</option><option>B</option><option>C</option></select>
                    <button class="btn btn-o btn-s">查询</button>
                  </div>
                </div>
                <table class="tb">
                  <thead><tr><th style="width:36px"></th><th>客户</th><th>类型</th><th>等级</th><th>准入</th><th>主要联系人</th><th>电话</th><th class="num">合同</th><th class="num">未收</th></tr></thead>
                  <tbody>
                    <tr style="background:#eef4ff"><td><span class="badge b-info">✓</span></td><td><b>客户A</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000001</div></td><td>公司</td><td><span class="badge b-info">B</span></td><td><span class="badge b-ok">通过</span></td><td>李经理（财务）</td><td class="mono">138****0000</td><td class="num">3</td><td class="num" style="color:var(--bad)">¥288,328.13</td></tr>
                    <tr><td></td><td>客户B<div class="mono" style="color:#8a96ad;font-size:10.5px">T-000002</div></td><td>公司</td><td><span class="badge b-ok">A</span></td><td><span class="badge b-ok">通过</span></td><td>赵财务</td><td class="mono">139****1111</td><td class="num">1</td><td class="num" style="color:var(--ok)">¥0.00</td></tr>
                    <tr><td></td><td>客户C<div class="mono" style="color:#8a96ad;font-size:10.5px">T-000003</div></td><td>公司</td><td><span class="badge b-bad">C</span></td><td><span class="badge b-warn">有条件通过</span></td><td>陈对接</td><td class="mono">137****2222</td><td class="num">2</td><td class="num" style="color:var(--bad)">¥15,200.00</td></tr>
                    <tr><td></td><td>张三个体<div class="mono" style="color:#8a96ad;font-size:10.5px">T-000001</div></td><td>个人</td><td><span class="badge b-info">B</span></td><td><span class="badge b-ok">通过</span></td><td>张三</td><td class="mono">135****4444</td><td class="num">1</td><td class="num" style="color:var(--warn)">¥3,892.50</td></tr>
                  </tbody>
                </table>
                <div style="display:flex;padding:10px 14px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">
                  <span>共 294 户（演示列 4 户）｜ 点击行选中</span>
                  <span class="lnk" style="margin-left:auto" onclick="openTenantModal()">＋ 新建客户</span>
                </div>
              </div>
              <div class="card">
                <h3>已选客户 · 客户A <span class="badge b-info" style="margin-left:4px">B 级</span></h3>
                <div class="dl">
                  <span class="dt">客户编号</span><span class="dv mono">T-000001</span><span></span>
                  <span class="dt">类型 / 信用代码</span><span class="dv mono">公司 · 91310***********</span><span class="badge b-ok">已核验</span>
                  <span class="dt">法定代表人</span><span class="dv">王××</span><span></span>
                  <span class="dt">行业</span><span class="dv">软件和信息技术服务业</span><span></span>
                  <span class="dt">准入结论</span><span class="dv">通过</span><span class="badge b-ok">可签约</span>
                  <span class="dt">获客渠道</span><span class="dv">中介A（A-023 · 中介）</span><span></span>
                  <span class="dt">首次签约日</span><span class="dv mono">2026-10-20</span><span class="badge b-info">首签</span>
                </div>
                <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
                <h4 style="margin-top:0">联系人（3）</h4>
                <table class="tb">
                  <thead><tr><th>姓名</th><th>角色</th><th>电话</th><th>默认</th></tr></thead>
                  <tbody>
                    <tr><td>李经理</td><td>财务</td><td class="mono">138****0000</td><td><span class="badge b-ok">是</span></td></tr>
                    <tr><td>王主管</td><td>签约</td><td class="mono">138****9999</td><td>—</td></tr>
                    <tr><td>陈助理</td><td>紧急</td><td class="mono">137****8888</td><td>—</td></tr>
                  </tbody>
                </table>
                <div class="okbar" style="margin-top:10px">三口径：应收 ¥1,438,328.13 ｜ 已收 ¥1,150,000.00 ｜ 未收 ¥288,328.13</div>
                <div class="warnbar" style="margin-top:8px">有未收 → 签约前须清欠或走特批（总经理）</div>
              </div>
            </div>
            <div class="hint">口径：黑名单客户强拦截；准入「未查 / 拒绝」不得进入下一步；个人客户必填证件号（脱敏）；选中行后右侧卡片实时刷新。</div>
          </div>

          <!-- ========== 第 2 步 房源 ========== -->
          <div class="wiz-pane" data-pane="2">
            <div class="grid2o">
              <div class="card t">
                <div style="padding:12px 14px;border-bottom:1px solid var(--line)">
                  <h3 style="margin:0 0 10px">第 2 步 · 选择房源</h3>
                  <div class="filters" style="margin:0">
                    <span class="chip on">3 号楼 A 幢</span><span class="chip">3 号楼 B 幢</span>
                    <span class="chip on">空置</span><span class="chip">锁定</span><span class="chip">整备中</span>
                    <button class="btn btn-o btn-s" style="margin-left:auto">从出租矩阵选择</button>
                  </div>
                </div>
                <table class="tb">
                  <thead><tr><th style="width:36px"></th><th>房号</th><th>楼栋</th><th>幢</th><th>楼层</th><th class="num">计租面积</th><th>口径</th><th>状态</th><th class="num">挂牌单价</th></tr></thead>
                  <tbody>
                    <tr style="background:#eef4ff"><td><span class="badge b-info">✓</span></td><td class="mono">3|A|1203</td><td>3 号楼</td><td>A</td><td>十二层</td><td class="num">168.00</td><td>建筑面积</td><td><span class="badge b-gray">空置</span></td><td class="num">¥2.50</td></tr>
                    <tr><td></td><td class="mono">3|A|1205</td><td>3 号楼</td><td>A</td><td>十二层</td><td class="num">200.00</td><td>建筑面积</td><td><span class="badge b-gray">空置</span></td><td class="num">¥2.50</td></tr>
                    <tr><td></td><td class="mono">3|A|1206</td><td>3 号楼</td><td>A</td><td>十二层</td><td class="num">120.00</td><td>建筑面积</td><td><span class="badge b-gray">空置</span></td><td class="num">¥2.50</td></tr>
                    <tr><td></td><td class="mono">2|B|0801</td><td>3 号楼</td><td>B</td><td>八层</td><td class="num">150.00</td><td>建筑面积</td><td><span class="badge b-info">锁定</span></td><td class="num">¥2.30</td></tr>
                    <tr style="color:#8a96ad"><td><span class="badge b-gray">✕</span></td><td class="mono">3|A|0910</td><td>3 号楼</td><td>A</td><td>九层</td><td class="num">120.00</td><td>建筑面积</td><td><span class="badge b-warn">退租中</span></td><td class="num">¥2.50</td></tr>
                  </tbody>
                </table>
                <div style="padding:10px 14px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">仅列空置 / 锁定 / 整备中；<b>在租与退租中不可选</b>（末行置灰演示，hover 提示「请先完成退租后再签约」）</div>
              </div>
              <div class="card">
                <h3>已选房号（1）</h3>
                <div style="display:flex;align-items:center;gap:8px;background:#eef4ff;border-radius:8px;padding:10px 12px;margin-bottom:10px">
                  <span class="mono" style="font-weight:700">3|A|1203</span><span style="font-size:12px;color:#5b6673">168.00 ㎡ · 建筑面积</span>
                  <span class="lnk" style="margin-left:auto">移除</span>
                </div>
                <div class="dl">
                  <span class="dt">合计计租面积</span><span class="dv mono">168.00 ㎡</span><span></span>
                  <span class="dt">面积口径</span><span class="dv">建筑面积</span><span class="badge b-info">与 unit.rent_area 一致</span>
                  <span class="dt">交付标准</span><span class="dv">标准（合同可覆盖）</span><span></span>
                  <span class="dt">预计交付日</span><span class="dv mono">2026-11-01</span><span></span>
                  <span class="dt">拆分子房间</span><span class="dv">本房号无拆分记录</span><span class="badge b-gray">—</span>
                </div>
                <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
                <div style="font-size:12px;color:#5b6673;line-height:1.9">
                  多间房逐行添加（押几付几按合同总额校验）；<br>
                  拆分子房间（如 2091）与父房间不可同时选；<br>
                  跨幢房号须同属一个签约主体（账户归属校验）。
                </div>
              </div>
            </div>
            <div class="hint">交互：chips 按幢 / 状态过滤；「从出租矩阵选择」打开矩阵浮层（点选空置单元格）；锁定房号须物业解锁后方可签约。</div>
          </div>

          <!-- ========== 第 3 步 租期与日期 ========== -->
          <div class="wiz-pane" data-pane="3">
            <div class="card">
              <h3>第 3 步 · 租期与日期（八个日期）</h3>
              <div class="wiz-form">
                <div class="fld"><label>签约日</label><div class="v mono">2026-10-20</div></div>
                <div class="fld"><label>生效日（条件齐备日）</label><div class="v mono">2026-10-25</div></div>
                <div class="fld"><label>交付日（验收完成）</label><div class="v mono">2026-11-01</div></div>
                <div class="fld"><label>验收完成日</label><div class="v mono">2026-11-03</div></div>
                <div class="fld"><label>装修期起</label><div class="v mono">2026-11-01</div></div>
                <div class="fld"><label>装修期止</label><div class="v mono">2026-12-31</div></div>
                <div class="fld"><label>免租期起</label><div class="v mono">2026-11-01</div></div>
                <div class="fld"><label>免租期止（free_end）</label><div class="v mono">2027-01-29</div></div>
                <div class="fld"><label>起租日（= free_end + 1）</label><div class="v mono" style="border-color:#9fd8ba">2027-01-30 ✓</div></div>
                <div class="fld"><label>到期日（租期最后一日）</label><div class="v mono">2030-01-31</div></div>
                <div class="fld"><label>免租天数（自动）</label><div class="v mono">90 天</div></div>
                <div class="fld"><label>免租性质 / 追回口径</label><div class="v mono">组合 · 按比例追回</div></div>
              </div>
              <div style="border-top:1px dashed var(--line);margin:14px 0"></div>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:11.5px;color:#5b6673">
                <span class="badge b-gray">签约 10-20</span>→<span class="badge b-gray">生效 10-25</span>→<span class="badge b-gray">交付 11-01</span>→<span class="badge b-info">装修 11-01~12-31</span>→<span class="badge b-warn">免租 11-01~2027-01-29（90 天）</span>→<span class="badge b-ok">起租 2027-01-30</span>→<span class="badge b-ok">到期 2030-01-31</span>
              </div>
              <div class="okbar" style="margin-top:10px">✓ 日期链校验通过：签约 ≤ 生效 ≤ 交付；装修期含于免租期；起租日 = 免租结束次日；到期日 ＞ 起租日</div>
            </div>
            <div class="grid3" style="margin-top:14px">
              <div class="card-in"><h4>租期试算</h4><div style="font-size:12.5px;line-height:2">总租期 <b class="mono">1,096 天</b>（3 年）<br>免租占比 <b class="mono">8.2%</b>（90/1,096）<br>跨自然年 <b class="mono">4 个</b></div></div>
              <div class="card-in"><h4>账单预览</h4><div style="font-size:12.5px;line-height:2">押二付三 → <b class="mono">12 期</b><br>首期 period_from = <span class="mono">2027-01-30</span><br>应付日 = 每期首月 5 日</div></div>
              <div class="card-in"><h4>提醒预览</h4><div style="font-size:12.5px;line-height:2">到期 T−180/90/60/30<br>免租结束 T−15 ｜ 递增生效 T−30<br>续租申请提前 60 天</div></div>
            </div>
            <div class="hint">交互：改任一日期即时重算链条与试算卡；「满 N 年」倒推勿错一天（系统按起租日 + N 年 − 1 天回填到期日）；免租期须含装修期，否则阻断。</div>
          </div>

          <!-- ========== 第 4 步 租金与优惠 ========== -->
          <div class="wiz-pane" data-pane="4">
            <div class="grid2o">
              <div class="card">
                <h3>第 4 步 · 租金与优惠</h3>
                <div class="wiz-form">
                  <div class="fld"><label>季度租金（元/季，不含税）</label><div class="v mono">¥114,062.50</div><div style="font-size:10.5px;color:#8a96ad;margin-top:3px;grid-column:1/-1">折合 2.50 元/㎡/天（NER / 让利率按天单价口径测算）· 月租金 = 季度租金 ÷ 3 = ¥38,020.83</div></div>
                  <div class="fld"><label>计租面积（㎡）</label><div class="v mono">500.00</div></div>
                  <div class="fld"><label>递增规则</label><div class="v mono">第 2 年起 5%，封顶 —</div></div>
                  <div class="fld"><label>递增基数</label><div class="v mono">上一年度租金</div></div>
                  <div class="full"><label style="font-size:11.5px;color:#8a96ad">优惠方式（多选，先免后折）</label>
                    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">
                      <span class="chip on">起租免租 3 个月 ✓</span><span class="chip on">装修补贴 150 元/㎡ ✓</span>
                      <span class="chip">递增冻结</span><span class="chip">年付 97 折</span><span class="chip">物业减免</span><span class="chip">押金减半</span>
                    </div>
                  </div>
                  <div class="full hint" style="margin-top:0">默认口径：免租只免房租、不含物业费；免租金额按当期（递增后）租金计；长免租必配追回条款。</div>
                </div>
              </div>
              <div class="calc">
                <h3 style="margin-top:0">实时测算</h3>
                <div class="row"><span>月租金</span><b class="mono">¥38,020.83</b></div>
                <div class="row"><span>全周期应收</span><span class="mono">¥1,438,328.13</span></div>
                <div class="row"><span>让利合计</span><span class="mono" style="color:var(--warn)">−¥189,062.50</span></div>
                <div class="ner"><div style="font-size:11px;color:#5b6673">净有效单价 NER</div><div class="v">¥2.28 <span style="font-size:11px;font-weight:400">元/㎡/天</span></div></div>
                <div class="warnbar">让利率 13.1% ＞ 8% → 自动标记，P5 起流转复核</div>
                <div style="border-top:1px dashed var(--line);margin:10px 0"></div>
                <div style="font-size:11.5px;color:#8a96ad;margin-bottom:4px">分期净应收（前 3 年）</div>
                <div class="row"><span>第 1 年</span><span class="mono">¥267,187.50</span></div>
                <div class="row"><span>第 2 年</span><span class="mono">¥479,062.50</span></div>
                <div class="row"><span>第 3 年</span><span class="mono">¥503,015.63</span></div>
                <div class="hint" style="margin-top:8px">会计口径（直线法）月均确认 ¥35,760.75，与现金流口径分列两套（税务需台账支撑）。</div>
              </div>
            </div>
            <div class="hint">交互：右侧测算面板随录入实时刷新（防抖 300ms）；NER 与让利率超阈值即时预警；优惠录入后自动生成 rent_concessions 结构化登记（让利 100% 可审计）。</div>
          </div>

          <!-- ========== 第 5 步 确认 ========== -->
          <div class="wiz-pane" data-pane="5">
            <div class="grid2o">
              <div class="card">
                <h3>第 5 步 · 确认提交</h3>
                <div class="dl">
                  <span class="dt">客户</span><span class="dv">客户A（T-000001 · B 级）</span><span></span>
                  <span class="dt">房号</span><span class="dv mono">3|A|1203 · 168.00 ㎡</span><span></span>
                  <span class="dt">租期</span><span class="dv mono">2027-01-30 ~ 2030-01-31（3 年）</span><span></span>
                  <span class="dt">免租 / 递增</span><span class="dv mono">90 天 · 第 2 年起 5%</span><span></span>
                  <span class="dt">月租金 / 全周期应收</span><span class="dv mono">¥38,020.83 / ¥1,438,328.13</span><span></span>
                  <span class="dt">NER / 让利率</span><span class="dv mono">¥2.28 · 13.1%</span><span class="badge b-warn">＞8% 待复核</span>
                  <span class="dt">付款 / 押金</span><span class="dv mono">押二付三 · ¥76,041.66</span><span></span>
                  <span class="dt">签约主体 / 税率</span><span class="dv mono">出租方主体 · 9%</span><span></span>
                  <span class="dt">收款账号</span><span class="dv mono">银行尾号 …9557（默认户快照）</span><span></span>
                </div>
              </div>
              <div class="card">
                <h3>提交前校验</h3>
                <div style="font-size:12.5px;line-height:2.2">
                  <span class="badge b-ok">✓</span> 日期链校验通过<br>
                  <span class="badge b-ok">✓</span> 收款计划合计 = 合同总额<br>
                  <span class="badge b-ok">✓</span> 房号无在租冲突<br>
                  <span class="badge b-ok">✓</span> 客户准入通过、无黑名单<br>
                  <span class="badge b-warn">⚠</span> 让利率 13.1% ＞ 8% → 标记复核（不阻断）
                </div>
                <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
                <h4 style="margin-top:0">后续自动动作（不在本流程）</h4>
                <div style="font-size:12px;color:#5b6673;line-height:1.9">
                  ① 用印 + 生效条件满足 → lc 进入 signed / leasing；<br>
                  ② <b>成交渠道与佣金结算不在新建合同流程</b>——合同签署且首期款到账后，佣金模块按渠道规则自动计提（中介费 / 招商服务费）→ 人工确认 → 结算；<br>
                  ③ 退租时按未履约月数比例冲回（追索期 12 个月）。
                </div>
                <div style="border-top:1px dashed var(--line);margin:12px 0"></div>
                <button class="btn btn-p" style="width:100%;padding:9px">提交并送审（lc：draft → pending_sign）</button>
                <div style="font-size:11.5px;color:#8a96ad;margin-top:8px">提交后生成合同号与合同编号；用印与生效条件满足后由系统管理员执行审批记录；扫描件归档 + SHA-256。</div>
              </div>
            </div>
            <div class="hint">交互：任一步骤回改后汇总卡与校验清单实时刷新；提交为幂等操作（Idempotency-Key）；送审后合同进入待签约，消息中心通知系统管理员。</div>
          </div>

        </div>
        <div class="wiz-foot">
          <div><button class="btn btn-o" onclick="wizPrev()">← 上一步</button> <button class="btn btn-o">存草稿</button></div>
          <div style="font-size:11.5px;color:#8a96ad" id="wizTip">当前第 1 步 / 共 5 步 · 选择客户</div>
          <button class="btn btn-p" id="wizNextBtn" onclick="wizNext()">下一步：房源 →</button>
        </div>
        <div class="hint">日期链实时校验：交付日 → 免租期 → 起租日 → 到期日；任一非法组合（起租日 ≠ 免租结束次日等）阻断并提示；每步可存草稿，离开有未保存提示；步骤条可点击回跳已完成的步骤。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>五步向导每步均有完整界面（客户 → 房源 → 租期与日期 → 租金与优惠 → 确认），步骤条点击可回跳；<b>成交渠道与佣金结算不在本流程</b>——合同签署且首期款到账后由佣金模块自动计提、人工确认后结算；右侧测算面板随录入实时刷新（防抖 300ms）；NER 与让利率超阈值即时预警；提交时执行日期链、佣金方案、状态机三类校验，任一不过即阻断并列出原因。</p>
</section>
</template>
