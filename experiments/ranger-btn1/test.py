"""Run from the patched MeshCore checkout. All hardware I/O is simulated."""
import tempfile,subprocess
from pathlib import Path
base=Path('src/helpers/ui')
ui=(base/'companion-new/UITask.cpp').read_text()
src="""#include <cassert>
#include <cstdint>
#define HIGH 1
#define LOW 0
#define INPUT_PULLUP 2
#define INPUT_PULLDOWN 3
#define INPUT 4
#define PIN_LED1 35
uint32_t t=20;
bool level=HIGH,led=false;
int nearCount=0,floodCount=0,gps=0,mute=0;
uint32_t millis(){return t;}
int digitalRead(int pin){assert(pin==33);return level;}
int analogRead(int){assert(false);return 0;}
void digitalWrite(int pin,int state){assert(pin==35);led=state;}
void pinMode(int pin,int mode){assert(pin==33 && mode==INPUT_PULLUP);}
void rangerAdvert(bool flood){if(flood)floodCount++;else nearCount++;}
void toggleGPS(){gps++;}
void toggleBuzzer(){mute++;}
struct Sensors{bool isGPSDetected(){return false;}} sensors;
""" + (base/'MomentaryButton.h').read_text().replace('#include <Arduino.h>','').replace('#pragma once','')+(base/'MomentaryButton.cpp').read_text().replace('#include "MomentaryButton.h"','')+"""
MomentaryButton user_btn(33,3000,true,true);
""" +ui[ui.index('static volatile bool rangerEdge'):ui.index('void UITask::begin(')]+ui[ui.index('void UITask::loop()'):ui.index('#if defined(UI_HAS_ROTARY_INPUT)',ui.index('void UITask::loop()'))].replace('UITask::','')+"""
}
void advance(int ms){for(int i=0;i<ms;i+=2){if(rangerPolling())loop(); t+=2;}}
void edge(bool high){level=high;rangerWake();advance(2);}
void tap(){edge(LOW); advance(75); assert(led);edge(HIGH);advance(90);}
int main(){
 user_btn.begin();rangerFeedback=t+500;
 advance(50);assert(led);advance(600);assert(!led && !rangerPolling());
 edge(LOW);edge(HIGH);advance(500);assert(!nearCount);
 tap();advance(550);assert(nearCount==1 && !led);
 tap();tap();advance(550);assert(floodCount==1 && nearCount==1);
 tap();tap();tap();advance(550);assert(!gps && floodCount==1 && nearCount==1);
 edge(LOW);advance(3100);assert(led&&mute==1);edge(HIGH);advance(600);
 assert(!rangerPolling() && !led && nearCount==1 && floodCount==1 && mute==1);
}
"""
with tempfile.TemporaryDirectory(dir='.') as d:
 exe=d+'/test'
 subprocess.run(['clang++','-std=c++17','-x','c++','-','-o',exe],input=src,text=True,check=True)
 subprocess.run([exe],check=True)
 print('Simulated pin 33 idle wake, bounce, timed tap, double, triple, long hold and return to idle passed')
