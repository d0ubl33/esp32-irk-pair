// USB only. No NVS bond persistence or radio activity until armed.
#include <stdio.h>
#include <stdatomic.h>
#include <string.h>
#include <unistd.h>
#include "esp_system.h"
#include "nvs_flash.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "host/ble_hs.h"
#include "host/ble_store.h"
#include "services/gap/ble_svc_gap.h"
#include "services/gatt/ble_svc_gatt.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#if CONFIG_BT_NIMBLE_NVS_PERSIST
#error Enrollment requires volatile storage
#endif
void ble_store_config_init(void);
static ble_store_write_fn *ram_write;
static atomic_bool ready, armed, finished;
static char name[24];

static int on_store(int type, const union ble_store_value *value) {
    int result = ram_write(type, value);
    if (!result && armed && !finished && type == BLE_STORE_OBJ_TYPE_PEER_SEC &&
        value->sec.irk_present) {
        // NimBLE stores the peer identity in little-endian order.
        char hex[33];
        for (int i=0; i<16; i++)
            snprintf(hex+2*i,3,"%02x",value->sec.irk[15-i]);
        printf("\nOWNER_KEY %s\n", hex);
        finished = true;
    }
    return result;
}

static int read_location(uint16_t conn, uint16_t attr,
                         struct ble_gatt_access_ctxt *ctx, void *arg) {
    const uint8_t unspecified = 0;
    return os_mbuf_append(ctx->om,&unspecified,1) ? BLE_ATT_ERR_INSUFFICIENT_RES : 0;
}
// Standard heart-rate service for watch discovery. No measurements are emitted.
static const struct ble_gatt_chr_def chars[] = {
    {.uuid=BLE_UUID16_DECLARE(0x2a37),.access_cb=read_location,
     .flags=BLE_GATT_CHR_F_NOTIFY},
    {.uuid=BLE_UUID16_DECLARE(0x2a38),.access_cb=read_location,
     .flags=BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_ENC},
    {0}
};
static const struct ble_gatt_svc_def services[] = {
    {.type=BLE_GATT_SVC_TYPE_PRIMARY,.uuid=BLE_UUID16_DECLARE(0x180d),.characteristics=chars},
    {0}
};

static int gap_event(struct ble_gap_event *ev,void *arg) {
    switch(ev->type) {
    case BLE_GAP_EVENT_CONNECT:
        if(!ev->connect.status) {
            puts("CONNECTED");
            int rc=ble_gap_security_initiate(ev->connect.conn_handle);
            if(rc && rc!=BLE_HS_EALREADY) { printf("PAIR_ERROR %d\n",rc); finished=true; }
        } else finished=true;
        break;
    case BLE_GAP_EVENT_DISCONNECT:
    case BLE_GAP_EVENT_ADV_COMPLETE:
        finished=true;
        break;
    case BLE_GAP_EVENT_ENC_CHANGE:
        if(ev->enc_change.status) finished=true;
        break;
    }
    return 0;
}

static void sync_host(void) {
    ble_addr_t addr;
    if(ble_hs_id_gen_rnd(0,&addr) || ble_hs_id_set_rnd(addr.val)) return;
    snprintf(name,sizeof name,"IRK Pair %02X%02X",addr.val[1],addr.val[0]);
    if(!ble_svc_gap_device_name_set(name)) ready=true;
}

static int advertise(void) {
    static ble_uuid16_t hr=BLE_UUID16_INIT(0x180d);
    struct ble_hs_adv_fields f={
        .flags=BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP,
        .name=(uint8_t*)name,.name_len=strlen(name),.name_is_complete=1,
        .uuids16=&hr,.num_uuids16=1,.uuids16_is_complete=1
    };
    struct ble_gap_adv_params p={
        .conn_mode=BLE_GAP_CONN_MODE_UND,.disc_mode=BLE_GAP_DISC_MODE_GEN
    };
    int rc=ble_gap_adv_set_fields(&f);
    if(rc) return rc;
    return ble_gap_adv_start(BLE_OWN_ADDR_RANDOM,NULL,120000,&p,gap_event,NULL);
}

static void host_task(void *arg) {
    nimble_port_run();
    nimble_port_freertos_deinit();
}
void app_main(void) {
    setvbuf(stdout,NULL,_IONBF,0);
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(nimble_port_init());
    ble_svc_gap_init();
    ble_svc_gatt_init();
    ESP_ERROR_CHECK(ble_gatts_count_cfg(services));
    ESP_ERROR_CHECK(ble_gatts_add_svcs(services));
    ble_hs_cfg.sync_cb=sync_host;
    ble_hs_cfg.sm_io_cap=BLE_HS_IO_NO_INPUT_OUTPUT;
    ble_hs_cfg.sm_bonding=1;
    ble_hs_cfg.sm_sc=1;
    ble_hs_cfg.sm_our_key_dist=BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_hs_cfg.sm_their_key_dist=BLE_SM_PAIR_KEY_DIST_ENC | BLE_SM_PAIR_KEY_DIST_ID;
    ble_store_config_init();
    ram_write=ble_hs_cfg.store_write_cb;
    ble_hs_cfg.store_write_cb=on_store;
    nimble_port_freertos_init(host_task);
    TickType_t start=0;
    char cmd[24]={0};
    unsigned n=0;
    for(;;) {
        char ch;
        while(read(STDIN_FILENO,&ch,1)==1) {
            if(ch=='\n'||ch=='\r') {
                cmd[n]=0; n=0;
                if(!strcmp(cmd,"STATUS")) printf("\nIRK_PAIR_V1 %s %s\n",ready?(armed?"BUSY":"READY"):"WAIT",name);
                if(!strcmp(cmd,"RESET") && armed) esp_restart();
                if(!strcmp(cmd,"PAIR") && ready && !armed) {
                    start=xTaskGetTickCount(); armed=true;
                    int rc=advertise();
                    if(rc) { printf("ADV_ERROR %d\n",rc); finished=true; }
                    else printf("PAIRING %s\n",name);
                }
            } else if(n<sizeof(cmd)-1) cmd[n++]=ch;
        }
        if(finished || (armed && xTaskGetTickCount()-start>pdMS_TO_TICKS(120000))) {
            vTaskDelay(pdMS_TO_TICKS(600));
            esp_restart();
        }
        vTaskDelay(pdMS_TO_TICKS(30));
    }
}
