<template>
<section v-pre class="screen" id="sc-contracts">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/contracts</span></div>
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
        <div class="me"><span class="av">财</span>张财务 · 财务</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>合同目录</h1><div class="sub">在租 17 · 已到期 3 · 退租中 1 · 已终止 110 ｜ 面积合计 23,930 ㎡</div></div>
          <div class="acts">
            <button class="btn btn-o">导入存量</button>
            <button class="btn btn-p">＋ 新增合同</button>
          </div>
        </div>
        <div class="filters">
          <select class="sel"><option>状态：全部 ▾</option><option>在租 leasing</option><option>已到期 expired</option><option>退租中 vacating</option><option>已终止 terminated</option></select>
          <select class="sel"><option>楼栋：全部 ▾</option><option>3 号楼</option></select>
          <select class="sel"><option>到期：近 12 个月 ▾</option><option>近 30 天</option><option>近 90 天</option></select>
          <input class="inp" style="width:180px" placeholder="搜索合同 / 承租人…">
          <span style="margin-left:auto;font-size:12px;color:#8a96ad">共 131 条</span>
        </div>
        <div class="card t">
          <table class="tb">
            <thead><tr><th>合同号</th><th>承租人</th><th>房号</th><th class="num">面积 ㎡</th><th class="num">月租金</th><th>起租日</th><th>到期日</th><th>状态</th><th>让利</th><th>操作</th></tr></thead>
            <tbody>
              <tr><td class="mono">202X-041</td><td>客户A</td><td class="mono">3|A|1203</td><td class="num">168.00</td><td class="num">¥19,614.00</td><td class="mono">2020-05-01</td><td class="mono">2023-04-30</td><td><span class="badge b-ok">在租</span></td><td><span class="badge b-ok">NER ¥2.28</span></td><td class="lnk">详情</td></tr>
              <tr><td class="mono">202X-012</td><td>客户B</td><td class="mono">2|B|0801</td><td class="num">400.00</td><td class="num">¥12,800.00</td><td class="mono">2021-06-15</td><td class="mono">2027-01-14</td><td><span class="badge b-ok">在租</span></td><td><span class="badge b-ok">NER ¥2.05</span></td><td class="lnk">详情</td></tr>
              <tr><td class="mono">202X-007</td><td>深圳ZZ咨询</td><td class="mono">1|A|0502</td><td class="num">220.00</td><td class="num">¥9,860.00</td><td class="mono">2019-09-01</td><td class="mono">2022-08-31</td><td><span class="badge b-warn">已到期</span></td><td>—</td><td class="lnk">详情</td></tr>
              <tr><td class="mono">202X-033</td><td>客户C</td><td class="mono">3|A|0910</td><td class="num">310.00</td><td class="num">¥15,200.00</td><td class="mono">2021-11-01</td><td class="mono">2024-10-31</td><td><span class="badge b-warn">退租中</span></td><td>—</td><td class="lnk">详情</td></tr>
              <tr><td class="mono">202X-088</td><td>客户A</td><td class="mono">3|A|1203</td><td class="num">500.00</td><td class="num">¥38,020.83</td><td class="mono">2027-02-01</td><td class="mono">2030-01-31</td><td><span class="badge b-info">已签约</span></td><td><span class="badge b-warn">让利 13.1% ⚠</span></td><td class="lnk">详情</td></tr>
              <tr><td class="mono">202X-015</td><td>南京VV实业</td><td class="mono">2|B|0303</td><td class="num">180.00</td><td class="num">¥7,450.00</td><td class="mono">2019-05-10</td><td class="mono">2022-05-09</td><td><span class="badge b-gray">已终止</span></td><td>—</td><td class="lnk">详情</td></tr>
            </tbody>
          </table>
          <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 14px;border-top:1px solid var(--line);font-size:12px;color:#8a96ad">
            <span>共 131 条　＜ 1 2 3 … 22 ＞</span>
            <span>批量操作：导出 Excel ｜ 批量生成收款计划 ｜ 标记已到期（需系统管理员审批）</span>
          </div>
        </div>
        <div class="hint">口径：退租后信息不展示（面积 / 房租 / 物业 / 押金 / 免租天数取<b>第一次记录在案</b>的值）；让利率 &gt; 8% 醒目标记并（P5）流转复核；敏感操作走审批记录（系统管理员执行 + audit_log 留痕）。</div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>筛选 / 搜索 / 排序 / 分页均走服务端查询（首屏 &lt; 1s）；列排序支持月租金与到期日；「标记已到期」等敏感操作弹出审批记录卡，由系统管理员执行同意 / 驳回；行点击进入合同详情。</p>
</section>
</template>
