#include <Arduino.h>
#include <Servo.h>

// Smart Vending Machine - Arduino Uno firmware contract.
// Gantry mapping: X moves left/right, Y moves up/down, and Z extends/retracts
// the gripper to reach a product. The gripper servo closes around the product;
// product locations are selected by XYZ coordinates, not per-slot motors.
//
// The Raspberry Pi sends newline-delimited commands such as:
//   DISPENSE_V2 command_id=... x_mm=... y_mm=... pickup_z_mm=...
//   quantity=1 sensor_timeout=12
//
// Update this pin map after confirming the motor drivers, limit switches,
// gripper hardware, sensor type, and electrical isolation for the real frame.
// The sketch starts with motors disabled and fails closed on all safety checks.

namespace Pins {
  const uint8_t X_STEP = 2;
  const uint8_t Y_STEP = 3;
  const uint8_t Z_STEP = 4;
  const uint8_t X_DIR = 5;
  const uint8_t Y_DIR = 6;
  const uint8_t Z_DIR = 7;
  const uint8_t DRIVER_ENABLE = 8;
  const uint8_t GRIPPER_SERVO = 9;
  const uint8_t DELIVERY_SENSOR = 10;
  const uint8_t X_LIMIT = 11;
  const uint8_t Y_LIMIT = 12;
  const uint8_t Z_LIMIT = 13;
}

namespace Config {
  const unsigned long SERIAL_BAUD = 115200;
  const unsigned long SERIAL_IDLE_TIMEOUT_MS = 120000;
  const unsigned long COMMAND_BUFFER_TIMEOUT_MS = 2000;
  const unsigned long STEP_PULSE_US = 700;
  const unsigned long SENSOR_POLL_MS = 10;
  const unsigned long MAX_HOME_STEPS = 20000;
  const unsigned long MAX_TRAVEL_STEPS = 50000;
  const float X_STEPS_PER_MM = 10.0f;
  const float Y_STEPS_PER_MM = 10.0f;
  const float Z_STEPS_PER_MM = 20.0f;
  const int GRIPPER_OPEN_ANGLE = 25;
  const int GRIPPER_CLOSED_ANGLE = 95;
  const unsigned long GRIPPER_SETTLE_MS = 500;
  const uint8_t DELIVERY_SENSOR_ACTIVE_STATE = LOW;
}

const size_t COMMAND_BUFFER_SIZE = 220;
const size_t COMMAND_ID_SIZE = 101;

Servo gripper;
char commandBuffer[COMMAND_BUFFER_SIZE];
size_t commandLength = 0;
unsigned long lastSerialActivity = 0;
unsigned long sensorEventCounter = 0;
char lastCommandId[COMMAND_ID_SIZE] = "";
char lastTerminalResponse[COMMAND_BUFFER_SIZE] = "";
bool commandInProgress = false;

void printFailure(const char* commandId, const char* errorCode) {
  char response[COMMAND_BUFFER_SIZE];
  snprintf(
    response,
    sizeof(response),
    "FAILED command_id=%s error_code=%s error_message=%s",
    commandId,
    errorCode,
    errorCode
  );
  Serial.println(response);
  strncpy(lastCommandId, commandId, COMMAND_ID_SIZE - 1);
  lastCommandId[COMMAND_ID_SIZE - 1] = '\0';
  strncpy(lastTerminalResponse, response, COMMAND_BUFFER_SIZE - 1);
  lastTerminalResponse[COMMAND_BUFFER_SIZE - 1] = '\0';
}

void printCompleted(const char* commandId) {
  char response[COMMAND_BUFFER_SIZE];
  sensorEventCounter++;
  snprintf(
    response,
    sizeof(response),
    "COMPLETED command_id=%s sensor_confirmed=true sensor_event_id=UNO-%lu",
    commandId,
    sensorEventCounter
  );
  Serial.println(response);
  strncpy(lastCommandId, commandId, COMMAND_ID_SIZE - 1);
  lastCommandId[COMMAND_ID_SIZE - 1] = '\0';
  strncpy(lastTerminalResponse, response, COMMAND_BUFFER_SIZE - 1);
  lastTerminalResponse[COMMAND_BUFFER_SIZE - 1] = '\0';
}

bool extractValue(const char* input, const char* key, char* output, size_t outputSize) {
  char pattern[40];
  snprintf(pattern, sizeof(pattern), "%s=", key);
  const char* start = strstr(input, pattern);
  if (start == nullptr) {
    return false;
  }
  start += strlen(pattern);
  const char* end = strchr(start, ' ');
  size_t length = end == nullptr ? strlen(start) : (size_t)(end - start);
  if (length == 0 || length >= outputSize) {
    return false;
  }
  memcpy(output, start, length);
  output[length] = '\0';
  return true;
}

bool extractLong(const char* input, const char* key, long* value) {
  char buffer[20];
  if (!extractValue(input, key, buffer, sizeof(buffer))) {
    return false;
  }
  char* end = nullptr;
  long parsed = strtol(buffer, &end, 10);
  if (end == buffer || *end != '\0') {
    return false;
  }
  *value = parsed;
  return true;
}

void enableDrivers(bool enabled) {
  // Most stepper drivers use active-low enable. Change this if the driver differs.
  digitalWrite(Pins::DRIVER_ENABLE, enabled ? LOW : HIGH);
}

bool limitTriggered(uint8_t pin) {
  return digitalRead(pin) == LOW;
}

bool pulseAxis(uint8_t stepPin, uint8_t dirPin, bool positive, unsigned long steps) {
  digitalWrite(dirPin, positive ? HIGH : LOW);
  for (unsigned long index = 0; index < steps; index++) {
    digitalWrite(stepPin, HIGH);
    delayMicroseconds(Config::STEP_PULSE_US);
    digitalWrite(stepPin, LOW);
    delayMicroseconds(Config::STEP_PULSE_US);
  }
  return true;
}

bool homeAxis(uint8_t stepPin, uint8_t dirPin, uint8_t limitPin) {
  if (limitTriggered(limitPin)) {
    return true;
  }
  digitalWrite(dirPin, LOW);
  for (unsigned long index = 0; index < Config::MAX_HOME_STEPS; index++) {
    if (limitTriggered(limitPin)) {
      return true;
    }
    digitalWrite(stepPin, HIGH);
    delayMicroseconds(Config::STEP_PULSE_US);
    digitalWrite(stepPin, LOW);
    delayMicroseconds(Config::STEP_PULSE_US);
  }
  return false;
}

bool homeGantry() {
  return homeAxis(Pins::X_STEP, Pins::X_DIR, Pins::X_LIMIT)
      && homeAxis(Pins::Y_STEP, Pins::Y_DIR, Pins::Y_LIMIT)
      && homeAxis(Pins::Z_STEP, Pins::Z_DIR, Pins::Z_LIMIT);
}

bool moveToPosition(long xMm, long yMm, long zMm) {
  unsigned long xSteps = (unsigned long)(xMm * Config::X_STEPS_PER_MM);
  unsigned long ySteps = (unsigned long)(yMm * Config::Y_STEPS_PER_MM);
  unsigned long zSteps = (unsigned long)(zMm * Config::Z_STEPS_PER_MM);
  if (xSteps > Config::MAX_TRAVEL_STEPS
      || ySteps > Config::MAX_TRAVEL_STEPS
      || zSteps > Config::MAX_TRAVEL_STEPS) {
    return false;
  }
  return pulseAxis(Pins::X_STEP, Pins::X_DIR, true, xSteps)
      && pulseAxis(Pins::Y_STEP, Pins::Y_DIR, true, ySteps)
      && pulseAxis(Pins::Z_STEP, Pins::Z_DIR, true, zSteps);
}

bool waitForDeliverySensor(unsigned long timeoutSeconds) {
  unsigned long deadline = millis() + (timeoutSeconds * 1000UL);
  while ((long)(millis() - deadline) < 0) {
    if (digitalRead(Pins::DELIVERY_SENSOR) == Config::DELIVERY_SENSOR_ACTIVE_STATE) {
      return true;
    }
    delay(Config::SENSOR_POLL_MS);
  }
  return false;
}

bool executeDispense(long xMm, long yMm, long zMm, long quantity, long sensorTimeout) {
  if (!homeGantry()) {
    return false;
  }
  gripper.write(Config::GRIPPER_OPEN_ANGLE);
  delay(Config::GRIPPER_SETTLE_MS);
  for (long item = 0; item < quantity; item++) {
    if (!homeGantry()) {
      return false;
    }
    if (!moveToPosition(xMm, yMm, zMm)) {
      return false;
    }
    gripper.write(Config::GRIPPER_CLOSED_ANGLE);
    delay(Config::GRIPPER_SETTLE_MS);
    // A production frame should add a grip sensor before enabling this path.
    gripper.write(Config::GRIPPER_OPEN_ANGLE);
    delay(Config::GRIPPER_SETTLE_MS);
    if (!waitForDeliverySensor((unsigned long)sensorTimeout)) {
      return false;
    }
  }
  return true;
}

void processCommand(char* input) {
  char commandId[COMMAND_ID_SIZE];
  if (strncmp(input, "DISPENSE_V2", 11) != 0
      || !extractValue(input, "command_id", commandId, sizeof(commandId))) {
    printFailure("UNKNOWN", "INVALID_COMMAND");
    return;
  }

  if (strcmp(commandId, lastCommandId) == 0 && lastTerminalResponse[0] != '\0') {
    Serial.println(lastTerminalResponse);
    return;
  }
  if (commandInProgress) {
    printFailure(commandId, "BUSY");
    return;
  }

  long xMm;
  long yMm;
  long pickupZMm;
  long quantity;
  long sensorTimeout;
  if (!extractLong(input, "x_mm", &xMm)
      || !extractLong(input, "y_mm", &yMm)
      || !extractLong(input, "pickup_z_mm", &pickupZMm)
      || !extractLong(input, "quantity", &quantity)
      || !extractLong(input, "sensor_timeout", &sensorTimeout)
      || xMm < 0 || yMm < 0 || pickupZMm < 0
      || quantity < 1 || sensorTimeout < 1 || sensorTimeout > 60) {
    printFailure(commandId, "INVALID_PARAMETERS");
    return;
  }

  commandInProgress = true;
  lastCommandId[0] = '\0';
  lastTerminalResponse[0] = '\0';
  Serial.print("STARTED command_id=");
  Serial.println(commandId);
  enableDrivers(true);
  bool completed = executeDispense(xMm, yMm, pickupZMm, quantity, sensorTimeout);
  enableDrivers(false);
  commandInProgress = false;
  if (completed) {
    printCompleted(commandId);
  } else {
    printFailure(commandId, "DISPENSE_FAILED");
  }
}

void setup() {
  pinMode(Pins::X_STEP, OUTPUT);
  pinMode(Pins::Y_STEP, OUTPUT);
  pinMode(Pins::Z_STEP, OUTPUT);
  pinMode(Pins::X_DIR, OUTPUT);
  pinMode(Pins::Y_DIR, OUTPUT);
  pinMode(Pins::Z_DIR, OUTPUT);
  pinMode(Pins::DRIVER_ENABLE, OUTPUT);
  pinMode(Pins::DELIVERY_SENSOR, INPUT_PULLUP);
  pinMode(Pins::X_LIMIT, INPUT_PULLUP);
  pinMode(Pins::Y_LIMIT, INPUT_PULLUP);
  pinMode(Pins::Z_LIMIT, INPUT_PULLUP);
  enableDrivers(false);
  gripper.attach(Pins::GRIPPER_SERVO);
  gripper.write(Config::GRIPPER_OPEN_ANGLE);
  Serial.begin(Config::SERIAL_BAUD);
  lastSerialActivity = millis();
  Serial.println("READY firmware=SMARTVEND_UNO_V1 protocol=DISPENSE_V2");
}

void loop() {
  while (Serial.available() > 0) {
    char incoming = (char)Serial.read();
    lastSerialActivity = millis();
    if (incoming == '\n' || incoming == '\r') {
      if (commandLength > 0) {
        commandBuffer[commandLength] = '\0';
        processCommand(commandBuffer);
        commandLength = 0;
      }
      continue;
    }
    if (commandLength >= COMMAND_BUFFER_SIZE - 1) {
      commandLength = 0;
      printFailure("UNKNOWN", "COMMAND_TOO_LONG");
      continue;
    }
    commandBuffer[commandLength++] = incoming;
  }

  if (!commandInProgress && millis() - lastSerialActivity > Config::SERIAL_IDLE_TIMEOUT_MS) {
    enableDrivers(false);
  }
}
