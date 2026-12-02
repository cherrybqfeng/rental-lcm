<script setup lang="ts">
import SwitchBar from './screens/SwitchBar.vue'
import Login from './screens/Login.vue'
import Contracts from './screens/Contracts.vue'
import ContractDetail from './screens/ContractDetail.vue'
import ContractWizard from './screens/ContractWizard.vue'
import Tenants from './screens/Tenants.vue'
import Ledger from './screens/Ledger.vue'
import Matrix from './screens/Matrix.vue'
import Agents from './screens/Agents.vue'
import Commission from './screens/Commission.vue'
import Exit from './screens/Exit.vue'
import Reminders from './screens/Reminders.vue'
import Admin from './screens/Admin.vue'
import MpHome from './screens/MpHome.vue'
import MpContract from './screens/MpContract.vue'
import Modals from './screens/Modals.vue'
</script>

<template>
  <SwitchBar />
  <div class="stage">
    <Login /><Contracts /><ContractDetail /><ContractWizard /><Tenants /><Ledger />
    <Matrix /><Agents /><Commission /><Exit /><Reminders /><Admin />
    <MpHome /><MpContract />
    <Modals />
  </div>
</template>
