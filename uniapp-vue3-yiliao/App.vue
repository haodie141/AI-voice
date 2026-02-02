<script>
export default {
  onLaunch() {
    console.log('App Launch')
  },
  onShow() {
    console.log('App Show')
  },
  onHide() {
    console.log('App Hide')
  }
}
</script>

<style>
/* 每个页面公共css */
page {
  background-color: #ffffff;
  height: 100%;
  width: 100%;
}

/* 移除全局默认边距 */
view, text, scroll-view {
  box-sizing: border-box;
}
</style>
