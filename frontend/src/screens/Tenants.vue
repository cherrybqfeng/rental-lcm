<template>
<section v-pre class="screen" id="sc-tenant">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/tenants</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav on"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav"><span class="ic"></span>提醒<span class="bdg">3</span></div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">招</span>李招商 · 招商</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>客户</h1><div class="sub">294 户 · 按承租人名称聚合（tenant_base）· 客户视图 = 合同聚合 + 无合同 manual 客户</div></div>
          <div class="acts"><button class="btn btn-o">导入客户</button><button class="btn btn-p" onclick="openTenantModal()">＋ 新增客户</button></div>
        </div>
        <div class="kpis">
          <div class="kpi"><div class="k">客户总数</div><div class="v">294 户</div></div>
          <div class="kpi"><div class="k">在租客户</div><div class="v" style="color:var(--ok)">17 户</div></div>
          <div class="kpi"><div class="k">C 级（高风险）</div><div class="v" style="color:var(--bad)">9 户</div></div>
          <div class="kpi"><div class="k">有欠租客户</div><div class="v" style="color:var(--warn)">6 户</div></div>
        </div>
        <div class="filters">
          <input class="inp" style="width:180px" placeholder="搜索客户名称 / 联系人…">
          <select class="sel"><option>类型：全部 ▾</option><option>公司</option><option>个人</option></select>
          <select class="sel"><option>等级：全部 ▾</option><option>A</option><option>B</option><option>C</option></select>
          <label style="font-size:12px;color:#5b6673;display:flex;align-items:center;gap:5px"><input type="checkbox"> 仅看黑名单</label>
        </div>
        <div class="grid2o">
          <div class="card t">
            <table class="tb">
              <thead><tr><th>客户</th><th>类型</th><th>主要联系人</th><th>等级</th><th class="num">合同</th><th class="num">未收</th><th>操作</th></tr></thead>
              <tbody>
                <tr class="ten-row on" data-ten="T-000001" onclick="showTenant('T-000001')"><td><b>客户A</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000001</div></td><td>公司</td><td>李经理<br><span class="mono" style="color:#8a96ad;font-size:10.5px">138****0000</span></td><td><span class="badge b-info">B</span></td><td class="num">3</td><td class="num">¥288,328.13</td><td class="lnk">详情</td></tr>
                <tr class="ten-row" data-ten="T-000002" onclick="showTenant('T-000002')"><td><b>客户B</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000002</div></td><td>公司</td><td>赵财务<br><span class="mono" style="color:#8a96ad;font-size:10.5px">139****1111</span></td><td><span class="badge b-ok">A</span></td><td class="num">1</td><td class="num" style="color:var(--ok)">¥0.00</td><td class="lnk">详情</td></tr>
                <tr class="ten-row" data-ten="T-000003" onclick="showTenant('T-000003')"><td><b>客户C</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000003</div></td><td>公司</td><td>陈对接<br><span class="mono" style="color:#8a96ad;font-size:10.5px">137****2222</span></td><td><span class="badge b-bad">C</span></td><td class="num">2</td><td class="num" style="color:var(--bad);font-weight:700">¥15,200.00</td><td class="lnk">详情</td></tr>
                <tr class="ten-row" data-ten="T-000002" onclick="showTenant('')"><td><b>深圳ZZ咨询</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000002</div></td><td>公司</td><td>刘签约<br><span class="mono" style="color:#8a96ad;font-size:10.5px">136****3333</span></td><td><span class="badge b-ok">A</span></td><td class="num">2</td><td class="num" style="color:var(--ok)">¥0.00</td><td class="lnk">详情</td></tr>
                <tr class="ten-row" data-ten="T-000001" onclick="showTenant('')"><td><b>张三个体</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000001</div></td><td>个人</td><td>张三<br><span class="mono" style="color:#8a96ad;font-size:10.5px">135****4444</span></td><td><span class="badge b-info">B</span></td><td class="num">1</td><td class="num" style="color:var(--warn)">¥3,892.50</td><td class="lnk">详情</td></tr>
                <tr class="ten-row" data-ten="T-000003" onclick="showTenant('')"><td><b>南京VV实业</b><div class="mono" style="color:#8a96ad;font-size:10.5px">T-000003</div></td><td>公司</td><td>周紧急<br><span class="mono" style="color:#8a96ad;font-size:10.5px">134****5555</span></td><td><span class="badge b-bad">C</span></td><td class="num">1</td><td class="num" style="color:var(--bad);font-weight:700">¥892.50</td><td class="lnk">详情</td></tr>
              </tbody>
            </table>
            <div style="padding:10px 14px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">共 294 户　＜ 1 2 3 … 22 ＞｜ 应收 / 已收 / 未收为该客户全部合同合计；已退客户保留在库（不物理删除）；黑名单客户签约时强拦截。</div>
          </div>
          <div class="card">
            <div class="ten-detail" id="td-T-000001">
              <h3>客户A <span class="badge b-info" style="margin-left:6px">B 级</span> <span class="badge b-ok" style="margin-left:4px">准入通过</span></h3>
              <div class="dl">
                <span class="dt">客户编号</span><span class="dv mono">T-000001</span><span></span>
                <span class="dt">类型</span><span class="dv">公司</span><span></span>
                <span class="dt">信用代码</span><span class="dv mono">91310***********</span><span class="badge b-ok">已核验</span>
                <span class="dt">法定代表人</span><span class="dv">王××</span><span></span>
                <span class="dt">行业</span><span class="dv">软件和信息技术服务业</span><span></span>
                <span class="dt">获客渠道</span><span class="dv">中介A（A-023 · 中介）</span><span></span>
                <span class="dt">首次签约日</span><span class="dv mono">2026-10-20</span><span class="badge b-info">首签</span>
                <span class="dt">证件有效期</span><span class="dv mono">—（公司）</span><span></span>
              </div>
              <h4 style="margin-top:14px">联系人（3）</h4>
              <table class="tb">
                <thead><tr><th>姓名</th><th>角色</th><th>电话</th><th>邮箱</th><th>默认</th></tr></thead>
                <tbody>
                  <tr><td>李经理</td><td>财务</td><td class="mono">138****0000</td><td class="mono">li@××.com</td><td><span class="badge b-ok">是</span></td></tr>
                  <tr><td>王主管</td><td>签约</td><td class="mono">138****9999</td><td class="mono">wang@××.com</td><td>—</td></tr>
                  <tr><td>陈助理</td><td>紧急</td><td class="mono">137****8888</td><td>—</td><td>—</td></tr>
                </tbody>
              </table>
              <h4>合同聚合（3 份）</h4>
              <table class="tb">
                <thead><tr><th>合同号</th><th>房号</th><th class="num">月租金</th><th>起租日</th><th>到期日</th><th>状态</th></tr></thead>
                <tbody>
                  <tr><td class="mono">202X-183</td><td class="mono">3|A|1203</td><td class="num">¥38,020.83</td><td class="mono">2027-01-30</td><td class="mono">2030-01-31</td><td><span class="badge b-info">已签约</span></td></tr>
                  <tr><td class="mono">202X-052</td><td class="mono">2|B|0801</td><td class="num">¥12,800.00</td><td class="mono">2024-03-01</td><td class="mono">2027-02-28</td><td><span class="badge b-ok">在租</span></td></tr>
                  <tr><td class="mono">202X-011</td><td class="mono">1|A|0502</td><td class="num">¥9,860.00</td><td class="mono">2022-06-01</td><td class="mono">2025-05-31</td><td><span class="badge b-gray">已终止</span></td></tr>
                </tbody>
              </table>
              <div class="okbar" style="margin-top:10px">三口径：应收 ¥1,438,328.13 ｜ 已收 ¥1,150,000.00 ｜ 未收 ¥288,328.13（= 各合同合计）</div>
            </div>
            <div class="ten-detail" id="td-T-000002" style="display:none">
              <h3>客户B <span class="badge b-ok" style="margin-left:6px">A 级</span> <span class="badge b-ok" style="margin-left:4px">准入通过</span></h3>
              <div class="dl">
                <span class="dt">客户编号</span><span class="dv mono">T-000002</span><span></span>
                <span class="dt">类型</span><span class="dv">公司</span><span></span>
                <span class="dt">信用代码</span><span class="dv mono">91110***********</span><span class="badge b-ok">已核验</span>
                <span class="dt">法定代表人</span><span class="dv">赵××</span><span></span>
                <span class="dt">行业</span><span class="dv">批发和零售业</span><span></span>
                <span class="dt">获客渠道</span><span class="dv">直客</span><span></span>
                <span class="dt">首次签约日</span><span class="dv mono">2021-06-10</span><span class="badge b-info">老客户</span>
              </div>
              <h4 style="margin-top:14px">联系人（1）</h4>
              <table class="tb">
                <thead><tr><th>姓名</th><th>角色</th><th>电话</th><th>邮箱</th><th>默认</th></tr></thead>
                <tbody>
                  <tr><td>赵财务</td><td>财务</td><td class="mono">139****1111</td><td class="mono">caiwu@example.com</td><td><span class="badge b-ok">是</span></td></tr>
                </tbody>
              </table>
              <h4>合同聚合（1 份）</h4>
              <table class="tb">
                <thead><tr><th>合同号</th><th>房号</th><th class="num">月租金</th><th>起租日</th><th>到期日</th><th>状态</th></tr></thead>
                <tbody>
                  <tr><td class="mono">202X-012</td><td class="mono">2|B|0801</td><td class="num">¥12,800.00</td><td class="mono">2021-06-15</td><td class="mono">2027-01-14</td><td><span class="badge b-ok">在租</span></td></tr>
                </tbody>
              </table>
              <div class="okbar" style="margin-top:10px">三口径：应收 ¥864,000.00 ｜ 已收 ¥864,000.00 ｜ 未收 ¥0.00（零欠租 · A 级）</div>
            </div>
            <div class="ten-detail" id="td-T-000003" style="display:none">
              <h3>客户C <span class="badge b-bad" style="margin-left:6px">C 级</span> <span class="badge b-warn" style="margin-left:4px">有条件通过</span></h3>
              <div class="dl">
                <span class="dt">客户编号</span><span class="dv mono">T-000003</span><span></span>
                <span class="dt">类型</span><span class="dv">公司</span><span></span>
                <span class="dt">信用代码</span><span class="dv mono">91330***********</span><span class="badge b-ok">已核验</span>
                <span class="dt">法定代表人</span><span class="dv">陈××</span><span></span>
                <span class="dt">行业</span><span class="dv">广播、电视、电影和录音制作业</span><span></span>
                <span class="dt">获客渠道</span><span class="dv">中介B（A-011 · 中介）</span><span></span>
                <span class="dt">首次签约日</span><span class="dv mono">2021-11-01</span><span></span>
              </div>
              <h4 style="margin-top:14px">联系人（2）</h4>
              <table class="tb">
                <thead><tr><th>姓名</th><th>角色</th><th>电话</th><th>邮箱</th><th>默认</th></tr></thead>
                <tbody>
                  <tr><td>陈对接</td><td>对接</td><td class="mono">137****2222</td><td>—</td><td><span class="badge b-ok">是</span></td></tr>
                  <tr><td>孙法务</td><td>签约</td><td class="mono">137****7777</td><td>—</td><td>—</td></tr>
                </tbody>
              </table>
              <h4>合同聚合（2 份）</h4>
              <table class="tb">
                <thead><tr><th>合同号</th><th>房号</th><th class="num">月租金</th><th>起租日</th><th>到期日</th><th>状态</th></tr></thead>
                <tbody>
                  <tr><td class="mono">202X-033</td><td class="mono">3|A|0910</td><td class="num">¥15,200.00</td><td class="mono">2021-11-01</td><td class="mono">2024-10-31</td><td><span class="badge b-warn">退租中</span></td></tr>
                  <tr><td class="mono">202X-019</td><td class="mono">2|B|1103</td><td class="num">¥8,600.00</td><td class="mono">2023-04-01</td><td class="mono">2026-03-31</td><td><span class="badge b-gray">已终止</span></td></tr>
                </tbody>
              </table>
              <div class="badbar" style="margin-top:10px">三口径：应收 ¥586,400.00 ｜ 已收 ¥571,200.00 ｜ 未收 ¥15,200.00（逾期 30 天 → M3 催收中）</div>
            </div>
            <div class="ten-detail" id="td-none" style="display:none">
              <h3>客户详情</h3>
              <p style="font-size:12.5px;color:#5b6673">该户详情面板与左侧列表行同构（基本信息 + 联系人 + 合同聚合 + 三口径）；演示数据内置前 3 户，其余行点击后由同一接口 <span class="mono">GET /tenants/{id}</span> 返回。</p>
              <div class="hint" style="margin-top:10px">字段清单见《架构与设计》4.3② 客户 tenant / tenant_contact 数据字典。</div>
            </div>
          </div>
        </div>
        <div class="hint">口径：客户视图 = 合同聚合（按 tenant_base）+ <span class="mono">tenantMaster</span> 中 manual 且无合同的客户（勿全量并入 294 户统计）；编号 C-xxxxxxx 按最早 signSeq 编制；证件号脱敏展示；已退客户保留在库。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>左侧列表行点击切换右侧详情（内置 3 户演示）；筛选 / 搜索 / 分页走服务端；「新增客户」走表单（公司必填信用代码、个人必填证件）；黑名单客户在新建合同选客户时强拦截并提示；联系人支持多角色（签约 / 财务 / 对接 / 紧急）与默认人唯一。</p>
</section>
</template>
