/*
 * Sound Alchemist — Waveshare ESP32-S3-AUDIO-Board (32184 / 32185).
 * Board pin assignments: https://docs.waveshare.com/ESP32-S3-AUDIO-Board
 * Codec driver API: https://components.espressif.com/components/espressif/esp_codec_dev
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "driver/i2s_tdm.h"
#include "driver/usb_serial_jtag.h"
#include "esp_codec_dev.h"
#include "esp_codec_dev_defaults.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "led_strip.h"

#define RATE 24000
#define CAPTURE_SAMPLES (RATE * 4)
#define MAX_BYTES (RATE * 8 * 2)
#define BLOCK 240
#define EXPANDER 0x20
#define LED_PIN 38
#define LED_COUNT 7
#define PA_BIT 1u
#define KEY1_BIT (1u << 1)
#define KEY2_BIT (1u << 2)
#define KEY3_BIT (1u << 3)

enum { HELLO=1, RECORD=2, CAPTURE=3, PLAY=4, STATUS=5 };
static i2c_master_dev_handle_t tca;
static esp_codec_dev_handle_t mic, speaker;
static led_strip_handle_t ring;
static int16_t *recording, *incoming;
static size_t recorded;
static int64_t last_hello;
static bool host_seen;
static const char *TAG = "alchemist";

static int64_t now_ms(void) { return esp_timer_get_time()/1000; }

static void light(uint8_t r, uint8_t g, uint8_t b) {
    if (!ring) return;
    for (int i=0;i<LED_COUNT;i++) led_strip_set_pixel(ring,i,r,g,b);
    led_strip_refresh(ring);
}

static esp_err_t read_reg(uint8_t reg,uint8_t *value) {
    return i2c_master_transmit_receive(tca,&reg,1,value,1,100);
}

static esp_err_t write_reg(uint8_t reg,uint8_t value) {
    uint8_t bytes[]={reg,value};
    return i2c_master_transmit(tca,bytes,sizeof(bytes),100);
}

static void amp(bool enabled) {
    uint8_t v;
    if (read_reg(3,&v)==ESP_OK)
        write_reg(3,enabled ? v|PA_BIT : v&~PA_BIT);
}

static void board_init(void) {
    i2c_master_bus_handle_t bus;
    i2c_master_bus_config_t bus_cfg = {
        .i2c_port=I2C_NUM_0,
        .sda_io_num=GPIO_NUM_11,
        .scl_io_num=GPIO_NUM_10,
        .clk_source=I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt=7,
        .flags.enable_internal_pullup=true
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&bus_cfg,&bus));
    i2c_device_config_t dev_cfg = {
        .dev_addr_length=I2C_ADDR_BIT_LEN_7,
        .device_address=EXPANDER,
        .scl_speed_hz=100000
    };
    ESP_ERROR_CHECK(i2c_master_bus_add_device(bus,&dev_cfg,&tca));
    // TCA9555 port 1: amplifier is P1_0; buttons are P1_1..3.
    // Preserve all unrelated expander pins, especially the camera/USB mux.
    uint8_t reg;
    ESP_ERROR_CHECK(read_reg(3,&reg));
    ESP_ERROR_CHECK(write_reg(3,reg&~PA_BIT));
    ESP_ERROR_CHECK(read_reg(7,&reg));
    ESP_ERROR_CHECK(write_reg(7,(reg&~PA_BIT)|KEY1_BIT|KEY2_BIT|KEY3_BIT));

    led_strip_config_t leds = {
        .strip_gpio_num=LED_PIN,.max_leds=LED_COUNT,
        .led_pixel_format=LED_PIXEL_FORMAT_GRB,.led_model=LED_MODEL_WS2812
    };
    led_strip_rmt_config_t rmt = {.clk_src=RMT_CLK_SRC_DEFAULT,.resolution_hz=10000000};
    if (led_strip_new_rmt_device(&leds,&rmt,&ring)!=ESP_OK) ring=NULL;
    light(0,4,10);

    gpio_config_t boot={.pin_bit_mask=1ULL<<GPIO_NUM_0,.mode=GPIO_MODE_INPUT,.pull_up_en=GPIO_PULLUP_ENABLE};
    ESP_ERROR_CHECK(gpio_config(&boot));

    i2s_chan_handle_t tx,rx;
    i2s_chan_config_t chan=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    chan.auto_clear=true;
    ESP_ERROR_CHECK(i2s_new_channel(&chan,&tx,&rx));
    // ES8311 mono playback uses standard I2S; ES7210 input uses four TDM slots.
    // The codec driver selects/compacts the physical input channel.
    i2s_std_config_t std={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=12,.bclk=13,.ws=14,.dout=16,.din=I2S_GPIO_UNUSED}
    };
    i2s_tdm_config_t tdm={
        .clk_cfg=I2S_TDM_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg=I2S_TDM_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO,
            I2S_TDM_SLOT0|I2S_TDM_SLOT1|I2S_TDM_SLOT2|I2S_TDM_SLOT3),
        .gpio_cfg={.mclk=12,.bclk=13,.ws=14,.dout=I2S_GPIO_UNUSED,.din=15}
    };
    tdm.slot_cfg.left_align=false;
    tdm.slot_cfg.ws_pol=false;
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx,&std));
    ESP_ERROR_CHECK(i2s_channel_init_tdm_mode(rx,&tdm));
    ESP_ERROR_CHECK(i2s_channel_enable(tx));
    ESP_ERROR_CHECK(i2s_channel_enable(rx));

    audio_codec_i2s_cfg_t data_cfg={.port=I2S_NUM_0,.rx_handle=rx,.tx_handle=tx};
    const audio_codec_data_if_t *data=audio_codec_new_i2s_data(&data_cfg);
    audio_codec_i2c_cfg_t ctrl={.port=I2C_NUM_0,.addr=ES8311_CODEC_DEFAULT_ADDR,.bus_handle=bus};
    const audio_codec_ctrl_if_t *out=audio_codec_new_i2c_ctrl(&ctrl);
    const audio_codec_gpio_if_t *gpio=audio_codec_new_gpio();
    es8311_codec_cfg_t dac={
        .ctrl_if=out,.gpio_if=gpio,.codec_mode=ESP_CODEC_DEV_WORK_MODE_DAC,
        .pa_pin=GPIO_NUM_NC,.use_mclk=true,
        .hw_gain={.pa_voltage=5.0,.codec_dac_voltage=3.3}
    };
    const audio_codec_if_t *dac_if=es8311_codec_new(&dac);
    ctrl.addr=ES7210_CODEC_DEFAULT_ADDR;
    const audio_codec_ctrl_if_t *in=audio_codec_new_i2c_ctrl(&ctrl);
    es7210_codec_cfg_t adc={
        .ctrl_if=in,.mic_selected=ES7210_SEL_MIC1|ES7210_SEL_MIC2|ES7210_SEL_MIC3|ES7210_SEL_MIC4
    };
    const audio_codec_if_t *adc_if=es7210_codec_new(&adc);
    if (!data||!out||!in||!gpio||!dac_if||!adc_if) ESP_ERROR_CHECK(ESP_FAIL);
    esp_codec_dev_cfg_t codec={.dev_type=ESP_CODEC_DEV_TYPE_OUT,.codec_if=dac_if,.data_if=data};
    speaker=esp_codec_dev_new(&codec);
    codec.dev_type=ESP_CODEC_DEV_TYPE_IN;codec.codec_if=adc_if;
    mic=esp_codec_dev_new(&codec);
    if (!speaker||!mic) ESP_ERROR_CHECK(ESP_FAIL);
    esp_codec_dev_sample_info_t output={.bits_per_sample=16,.channel=1,.sample_rate=RATE};
    esp_codec_dev_sample_info_t input={.bits_per_sample=16,.channel=4,.channel_mask=1,.sample_rate=RATE};
    ESP_ERROR_CHECK(esp_codec_dev_open(speaker,&output));
    ESP_ERROR_CHECK(esp_codec_dev_set_out_vol(speaker,30));
    ESP_ERROR_CHECK(esp_codec_dev_open(mic,&input));
    ESP_ERROR_CHECK(esp_codec_dev_set_in_gain(mic,24));
}

static bool host_ready(void) { return host_seen && now_ms()-last_hello<15000; }

static bool write_usb(const void *src,size_t len) {
    const uint8_t *p=src;
    while(len) {
        size_t chunk=len>512?512:len;
        int n=usb_serial_jtag_write_bytes(p,chunk,pdMS_TO_TICKS(700));
        if(n<=0) return false;
        p+=n;len-=n;
    }
    return true;
}

static bool send_packet(uint8_t type,const void *data,uint32_t len) {
    uint8_t h[12]={'S','A','0','1',type,0,0,0,len&255,(len>>8)&255,(len>>16)&255,(len>>24)&255};
    if(!write_usb(h,sizeof(h)) || (len && !write_usb(data,len))) {
        host_seen=false;
        return false;
    }
    return true;
}
static void status(const char *s) {
    if(host_ready()) send_packet(STATUS,s,strlen(s));
}
static void ready_light(void) {
    light(host_ready()?0:1,host_ready()?12:3,host_ready()?5:10);
}

static void capture(void) {
    light(18,0,0);status("Recording for four seconds");
    // Discard buffered old frames so the sample starts at the button press.
    int16_t block[BLOCK];
    for(int i=0;i<8;i++) {
        if(esp_codec_dev_read(mic,block,sizeof(block))!=ESP_CODEC_DEV_OK) {
            status("Microphone read failed");light(16,3,0);return;
        }
    }
    recorded=0;
    while(recorded<CAPTURE_SAMPLES) {
        size_t n=CAPTURE_SAMPLES-recorded;
        if(n>BLOCK) n=BLOCK;
        if(esp_codec_dev_read(mic,block,n*2)!=ESP_CODEC_DEV_OK) {
            status("Microphone read failed");light(16,3,0);return;
        }
        memcpy(recording+recorded,block,n*2);recorded+=n;
    }
    light(10,0,15);
    if(host_ready()) send_packet(CAPTURE,recording,recorded*2);
    ready_light();
}

static void playback(const int16_t *samples,size_t count,bool reverse) {
    if(!count) {status("Record something first");return;}
    status("Playing sample");light(8,6,0);
    amp(true);
    int16_t block[BLOCK];
    for(size_t offset=0;offset<count;) {
        size_t n=count-offset;if(n>BLOCK)n=BLOCK;
        for(size_t i=0;i<n;i++) {
            size_t pos=offset+i;
            block[i]=samples[reverse?count-1-pos:pos]/2;
        }
        if(esp_codec_dev_write(speaker,block,n*2)!=ESP_CODEC_DEV_OK) {
            status("Speaker write failed");break;
        }
        offset+=n;
    }
    memset(block,0,sizeof(block));
    for(int i=0;i<4;i++) esp_codec_dev_write(speaker,block,sizeof(block));
    amp(false);
    status("Ready");ready_light();
}

// Incremental, bounded decoder; discarded partial frames cannot permanently jam the board.
static uint8_t header[12];
static size_t hpos,body_pos;
static uint32_t body_len;
static int64_t last_byte;
static void handle_packet(void) {
    switch(header[4]) {
        case HELLO: host_seen=true;last_hello=now_ms();status("Ready — Sound Alchemist");ready_light();break;
        case RECORD: host_seen=true;last_hello=now_ms();capture();break;
        case PLAY: host_seen=true;last_hello=now_ms();playback(incoming,body_len/2,false);break;
    }
}
static void consume(uint8_t b) {
    static const char magic[]="SA01";
    if(hpos<4) {
        if(b==magic[hpos]) header[hpos++]=b;
        else {hpos=0;if(b=='S')header[hpos++]=b;}
        return;
    }
    if(hpos<12) {
        header[hpos++]=b;
        if(hpos<12)return;
        body_len=(uint32_t)header[8]|((uint32_t)header[9]<<8)|((uint32_t)header[10]<<16)|((uint32_t)header[11]<<24);
        body_pos=0;
        uint8_t k=header[4];
        if((k==HELLO||k==RECORD)&&body_len==0) {handle_packet();hpos=0;}
        else if(k!=PLAY||!body_len||body_len>MAX_BYTES||body_len%2) hpos=0;
        return;
    }
    ((uint8_t*)incoming)[body_pos++]=b;
    if(body_pos==body_len){handle_packet();hpos=0;}
}
static uint8_t buttons(void) {
    uint8_t pins=255;
    read_reg(1,&pins);
    return ((~pins)&(KEY1_BIT|KEY2_BIT|KEY3_BIT)) | (gpio_get_level(GPIO_NUM_0)?0:16);
}

void app_main(void) {
    recording=heap_caps_malloc(CAPTURE_SAMPLES*2,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    incoming=heap_caps_malloc(MAX_BYTES,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if(!recording||!incoming) ESP_ERROR_CHECK(ESP_ERR_NO_MEM);
    board_init();
    usb_serial_jtag_driver_config_t usb={.tx_buffer_size=4096,.rx_buffer_size=4096};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb));
    ESP_LOGI(TAG,"Ready");
    ready_light();
    uint8_t previous=buttons(),candidate=previous;
    int64_t changed=now_ms();
    while(true) {
        if(hpos && now_ms()-last_byte>3000) hpos=0;
        uint8_t bytes[4096];
        int n=usb_serial_jtag_read_bytes(bytes,sizeof(bytes),pdMS_TO_TICKS(10));
        for(int i=0;i<n;i++){last_byte=now_ms();consume(bytes[i]);}
        uint8_t current=buttons();
        if(current!=candidate){candidate=current;changed=now_ms();}
        if(candidate!=previous && now_ms()-changed>=35) {
            uint8_t pressed=candidate&~previous;previous=candidate;
            if(pressed&(KEY1_BIT|16)) capture();
            else if(pressed&KEY2_BIT) playback(recording,recorded,false);
            else if(pressed&KEY3_BIT) playback(recording,recorded,true);
        }
        if(n<=0) vTaskDelay(pdMS_TO_TICKS(10));
    }
}
