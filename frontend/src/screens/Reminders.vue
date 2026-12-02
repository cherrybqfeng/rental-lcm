<template>
<section v-pre class="screen" id="sc-reminder">
  <div class="browser">
    <div class="chrome"><span class="dot" style="background:#f16a6a"></span><span class="dot" style="background:#f5c542"></span><span class="dot" style="background:#5ec269"></span><span class="urlbar">http://nas.local:8080/reminders</span></div>
    <div class="app">
      <aside class="side">
        <div class="logo">租赁管理系统</div>
        <div class="nav"><span class="ic"></span>概览</div>
        <div class="nav"><span class="ic"></span>合同</div>
        <div class="nav"><span class="ic"></span>房源</div>
        <div class="nav"><span class="ic"></span>客户</div>
        <div class="nav"><span class="ic"></span>收款台账</div>
        <div class="nav"><span class="ic"></span>中介</div><div class="nav"><span class="ic"></span>佣金</div>
        <div class="nav"><span class="ic"></span>退租</div>
        <div class="nav on"><span class="ic"></span>提醒<span class="bdg">3</span></div>
        <div class="nav"><span class="ic"></span>系统管理</div>
        <div class="me"><span class="av">财</span>张财务 · 财务</div>
      </aside>
      <div class="main">
        <div class="pagehead">
          <div><h1>提醒中心</h1><div class="sub">12 类关键日期 · 每日 08:00 自动扫描 · 站内 + 小程序触达</div></div>
          <div class="acts"><button class="btn btn-o">手动扫描一次</button><button class="btn btn-o" onclick="markAll(this)">全部标为已读</button></div>
        </div>
        <div class="grid2o">
          <div class="card t">
            <div style="padding:12px 16px;border-bottom:1px solid var(--line);font-size:13.5px;font-weight:700">提醒规则（12 类，提前量可配置）</div>
            <table class="tb">
              <thead><tr><th>规则</th><th>渠道</th><th style="width:60px">启用</th></tr></thead>
              <tbody>
                <tr><td>合同到期 T−180/90/60/30</td><td>站内 + 小程序</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>每期租金应付 T−10</td><td>站内 + 小程序</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>逾期催收 1 / 15 / 30 日</td><td>站内 + 小程序</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>租金递增生效 T−30</td><td>站内</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>免租期结束 T−15</td><td>站内</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>退租交还 T−7</td><td>站内 + 小程序</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>押金退还时限（验收后 7–15 工作日）</td><td>站内 + 小程序</td><td><span class="badge b-ok">开</span></td></tr>
                <tr><td>装修期届满 T−7 ｜ 押金补足 ｜ 备案续备 ｜ 保险到期 ｜ 物业调价 T−60</td><td>站内</td><td><span class="badge b-ok">开</span></td></tr>
              </tbody>
            </table>
            <div style="padding:10px 16px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">共 12 类；提前量与接收角色均可按规则调整（仅系统管理员可改）。</div>
          </div>
          <div class="card t">
            <div style="padding:12px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center"><span style="font-size:13.5px;font-weight:700">消息</span><span class="badge b-bad" style="margin-left:8px">未读 <b id="unreadN">3</b></span></div>
            <div style="padding:12px 14px;display:flex;flex-direction:column;gap:10px" id="msgList">
              <div class="mp-card">
                <div style="display:flex;gap:8px;align-items:center"><span class="badge b-bad">逾期 30 日</span><span style="margin-left:auto;font-size:11px;color:#8a96ad">10-22 08:00</span></div>
                <div style="font-size:12.5px;margin-top:6px">客户C 第 2 期租金 ¥15,200.00 已逾期 30 天</div>
                <div style="font-size:11.5px;color:#5b6673">→ 进入 M3 法律催收：发解除通知并准备诉讼</div>
                <div class="lnk" style="font-size:12px;margin-top:4px">查看合同 →</div>
              </div>
              <div class="mp-card">
                <div style="display:flex;gap:8px;align-items:center"><span class="badge b-warn">到期 T−90</span><span style="margin-left:auto;font-size:11px;color:#8a96ad">10-21 08:00</span></div>
                <div style="font-size:12.5px;margin-top:6px">客户B 2027-01-14 到期（剩 84 天）</div>
                <div style="font-size:11.5px;color:#5b6673">→ 请启动续租意向沟通与市场对标</div>
                <div class="lnk" style="font-size:12px;margin-top:4px">查看客户 →</div>
              </div>
              <div class="mp-card">
                <div style="display:flex;gap:8px;align-items:center"><span class="badge b-info">递增 T−30</span><span style="margin-left:auto;font-size:11px;color:#8a96ad">10-20 08:00</span></div>
                <div style="font-size:12.5px;margin-top:6px">3 份合同租金将于 11 月上调 5%</div>
                <div style="font-size:11.5px;color:#5b6673">→ 核对新一期收款计划与开票信息</div>
                <div class="lnk" style="font-size:12px;margin-top:4px">查看收款计划 →</div>
              </div>
            </div>
            <div style="padding:10px 16px;border-top:1px solid var(--line);font-size:11.5px;color:#8a96ad">消息保留 90 天；已读不重复推送；P6 起逾期与到期提醒同步推送企业微信。</div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <p class="cap"><b>交互说明：</b>消息点击跳转来源对象（合同 / 客户 / 收款计划）；「全部已读」幂等；规则配置变更即时生效并记 audit_log；每日扫描任务失败时在消息中心置顶告警（配合 /healthz）。</p>
</section>
</template>
