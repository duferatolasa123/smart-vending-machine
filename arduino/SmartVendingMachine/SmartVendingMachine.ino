#include <Arduino.h>
#include <math.h>
#include <Servo.h>

// Smart Vending Machine - 3x5 product-rack firmware contract.
// X changes with column, Y changes with row, and Z reaches the product.
// The x_mm/y_mm command coordinates are the calibrated centre of R1C1.
// Each item is selected from its exact row/column in the cells list.
//
// Raspberry Pi command:
//   DISPENSE_V3 command_id=... x_mm=... y_mm=... pickup_z_mm=...
//   quantity=2 cells=1,1|1,2 sensor_timeout=60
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
  // Set these to measured centre-to-centre distances before enabling motion.
  // Zero intentionally makes the firmware fail closed rather than guess.
  const float RACK_COLUMN_PITCH_MM = 0.0f;
  const float RACK_ROW_PITCH_MM = 0.0f;
  const int GRIPPER_OPEN_ANGLE = 25;
  const int GRIPPER_CLOSED_ANGLE = 95;
  const unsigned long GRIPPER_SETTLE_MS = 500;
  const uint8_t DELIVERY_SENSOR_ACTIVE_STATE = LOW;
}

// 15 row/column pairs plus the command ID and fields fit in 360 bytes while
// keeping the Uno's SRAM use bounded.
const size_t COMMAND_BUFFER_SIZE = 360;
const size_t COMMAND_ID_SIZE = 101;
const uint8_t RACK_ROWS = 3;
const uint8_t RACK_COLUMNS = 5;
const uint8_t RACK_MAX_ITEMS = RACK_ROWS * RACK_COLUMNS;

struct RackCell {
  uint8_t row;
  uint8_t column;
};

Servo gripper;
char commandBuffer[COMMAND_BUFFER_SIZE];
size_t commandLength = 0;
char activeCommandId[COMMAND_ID_SIZE] = "";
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

bool waitForDeliverySensor(unsigned long deadline) {
  while ((long)(millis() - deadline) < 0) {
    if (digitalRead(Pins::DELIVERY_SENSOR) == Config::DELIVERY_SENSOR_ACTIVE_STATE) {
      return true;
    }
    delay(Config::SENSOR_POLL_MS);
  }
  return false;
}

bool waitForSensorClear(unsigned long deadline) {
  while ((long)(millis() - deadline) < 0) {
    if (digitalRead(Pins::DELIVERY_SENSOR) != Config::DELIVERY_SENSOR_ACTIVE_STATE) {
      return true;
    }
    delay(Config::SENSOR_POLL_MS);
  }
  return false;
}

bool parseRackCells(const char* input, RackCell* cells, uint8_t* cellCount) {
  char value[100];
  if (!extractValue(input, "cells", value, sizeof(value))) {
    return false;
  }

  *cellCount = 0;
  uint16_t used = 0;
  char* token = strtok(value, "|");
  while (token != nullptr) {
    if (*cellCount >= RACK_MAX_ITEMS) {
      return false;
    }
    char* rowEnd = nullptr;
    long row = strtol(token, &rowEnd, 10);
    if (rowEnd == token || *rowEnd != ',') {
      return false;
    }
    char* columnStart = rowEnd + 1;
    char* columnEnd = nullptr;
    long column = strtol(columnStart, &columnEnd, 10);
    if (columnEnd == columnStart || *columnEnd != '\0'
        || row < 1 || row > RACK_ROWS
        || column < 1 || column > RACK_COLUMNS) {
      return false;
    }
    uint8_t bitIndex = (uint8_t)((row - 1) * RACK_COLUMNS + column - 1);
    uint16_t bit = (uint16_t)1 << bitIndex;
    if ((used & bit) != 0) {
      return false;
    }
    used |= bit;
    cells[*cellCount].row = (uint8_t)row;
    cells[*cellCount].column = (uint8_t)column;
    (*cellCount)++;
    token = strtok(nullptr, "|");
  }
  return *cellCount > 0;
}

void formatRackCells(const RackCell* cells, uint8_t count, char* output, size_t outputSize) {
  if (count == 0) {
    strncpy(output, "none", outputSize - 1);
    output[outputSize - 1] = '\0';
    return;
  }
  output[0] = '\0';
  for (uint8_t index = 0; index < count; index++) {
    char part[10];
    snprintf(part, sizeof(part), "%s%u,%u", index == 0 ? "" : "|",
      (unsigned int)cells[index].row, (unsigned int)cells[index].column);
    size_t used = strlen(output);
    if (used + strlen(part) >= outputSize) {
      break;
    }
    strncat(output, part, outputSize - used - 1);
  }
}

bool calculateCellPosition(
  long rackX,
  long rackY,
  const RackCell& cell,
  long* xMm,
  long* yMm
) {
  if (Config::RACK_COLUMN_PITCH_MM <= 0.0f || Config::RACK_ROW_PITCH_MM <= 0.0f) {
    return false;
  }
  float x = rackX + ((float)cell.column - 1.0f) * Config::RACK_COLUMN_PITCH_MM;
  float y = rackY + ((float)cell.row - 1.0f) * Config::RACK_ROW_PITCH_MM;
  if (x < 0.0f || x > 2000.0f || y < 0.0f || y > 2000.0f) {
    return false;
  }
  *xMm = lroundf(x);
  *yMm = lroundf(y);
  return true;
}

bool executeDispense(
  long rackX,
  long rackY,
  long zMm,
  const RackCell* cells,
  uint8_t quantity,
  long sensorTimeout,
  uint8_t* deliveredCount,
  const char** errorCode
) {
  *deliveredCount = 0;
  *errorCode = "DISPENSE_FAILED";
  unsigned long jobDeadline = millis() + ((unsigned long)sensorTimeout * 1000UL);
  if (Config::RACK_COLUMN_PITCH_MM <= 0.0f || Config::RACK_ROW_PITCH_MM <= 0.0f) {
    *errorCode = "RACK_NOT_CALIBRATED";
    return false;
  }
  if (!homeGantry()) {
    *errorCode = "HOMING_FAILED";
    return false;
  }
  if ((long)(millis() - jobDeadline) >= 0) {
    *errorCode = "DELIVERY_SENSOR_TIMEOUT";
    return false;
  }
  gripper.write(Config::GRIPPER_OPEN_ANGLE);
  delay(Config::GRIPPER_SETTLE_MS);
  for (uint8_t item = 0; item < quantity; item++) {
    if ((long)(millis() - jobDeadline) >= 0) {
      *errorCode = "DELIVERY_SENSOR_TIMEOUT";
      return false;
    }
    long xMm;
    long yMm;
    if (!calculateCellPosition(rackX, rackY, cells[item], &xMm, &yMm)) {
      *errorCode = "INVALID_CELL_POSITION";
      return false;
    }
    // Require a fresh sensor transition for every individual item.
    if (!waitForSensorClear(jobDeadline)) {
      *errorCode = "SENSOR_NOT_CLEARED";
      return false;
    }
    if (!homeGantry()) {
      *errorCode = "HOMING_FAILED";
      return false;
    }
    if (!moveToPosition(xMm, yMm, zMm)) {
      *errorCode = "MOTION_LIMIT";
      return false;
    }
    if ((long)(millis() - jobDeadline) >= 0) {
      *errorCode = "DELIVERY_SENSOR_TIMEOUT";
      return false;
    }
    gripper.write(Config::GRIPPER_CLOSED_ANGLE);
    delay(Config::GRIPPER_SETTLE_MS);
    gripper.write(Config::GRIPPER_OPEN_ANGLE);
    delay(Config::GRIPPER_SETTLE_MS);
    if (!waitForDeliverySensor(jobDeadline)) {
      *errorCode = "DELIVERY_SENSOR_TIMEOUT";
      return false;
    }
    (*deliveredCount)++;
    sensorEventCounter++;
    Serial.print("PROGRESS command_id=");
    Serial.print(activeCommandId);
    Serial.print(" delivered=");
    Serial.print(*deliveredCount);
    Serial.print(" total=");
    Serial.print(quantity);
    Serial.print(" row=");
    Serial.print(cells[item].row);
    Serial.print(" column=");
    Serial.print(cells[item].column);
    Serial.print(" sensor_event_id=UNO-");
    Serial.println(sensorEventCounter);
  }
  return true;
}

void printTerminal(const char* commandId, const char* status, const char* errorCode,
                   const RackCell* deliveredCells, uint8_t deliveredCount) {
  char cellsText[100];
  char response[COMMAND_BUFFER_SIZE];
  formatRackCells(deliveredCells, deliveredCount, cellsText, sizeof(cellsText));
  if (strcmp(status, "COMPLETED") == 0) {
    snprintf(response, sizeof(response),
      "COMPLETED command_id=%s sensor_confirmed=true delivered_quantity=%u delivered_cells=%s sensor_event_id=UNO-%lu",
      commandId, (unsigned int)deliveredCount, cellsText, sensorEventCounter);
  } else {
    snprintf(response, sizeof(response),
      "FAILED command_id=%s sensor_confirmed=false delivered_quantity=%u delivered_cells=%s error_code=%s error_message=%s",
      commandId, (unsigned int)deliveredCount, cellsText, errorCode, errorCode);
  }
  Serial.println(response);
  strncpy(lastCommandId, commandId, COMMAND_ID_SIZE - 1);
  lastCommandId[COMMAND_ID_SIZE - 1] = '\0';
  strncpy(lastTerminalResponse, response, COMMAND_BUFFER_SIZE - 1);
  lastTerminalResponse[COMMAND_BUFFER_SIZE - 1] = '\0';
}

void processCommand(char* input) {
  char commandId[COMMAND_ID_SIZE];
  if (strncmp(input, "DISPENSE_V3", 11) != 0 || input[11] != ' '
      || !extractValue(input, "command_id", commandId, sizeof(commandId))) {
    printFailure("UNKNOWN", "INVALID_COMMAND");
    return;
  }

  if (strcmp(commandId, lastCommandId) == 0 && lastTerminalResponse[0] != '\0') {
    Serial.println(lastTerminalResponse);
    return;
  }
  if (commandInProgress && strcmp(commandId, activeCommandId) == 0) {
    Serial.print("STARTED command_id=");
    Serial.println(commandId);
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
  RackCell cells[RACK_MAX_ITEMS];
  uint8_t cellCount = 0;
  if (!extractLong(input, "x_mm", &xMm)
      || !extractLong(input, "y_mm", &yMm)
      || !extractLong(input, "pickup_z_mm", &pickupZMm)
      || !extractLong(input, "quantity", &quantity)
      || !extractLong(input, "sensor_timeout", &sensorTimeout)
      || !parseRackCells(input, cells, &cellCount)
      || xMm < 0 || yMm < 0 || pickupZMm < 0
      || quantity < 1 || quantity > RACK_MAX_ITEMS || cellCount != quantity
      || sensorTimeout < 1 || sensorTimeout > 60) {
    printFailure(commandId, "INVALID_PARAMETERS");
    return;
  }

  commandInProgress = true;
  strncpy(activeCommandId, commandId, COMMAND_ID_SIZE - 1);
  activeCommandId[COMMAND_ID_SIZE - 1] = '\0';
  lastTerminalResponse[0] = '\0';
  Serial.print("STARTED command_id=");
  Serial.println(commandId);
  enableDrivers(true);
  uint8_t deliveredCount = 0;
  const char* errorCode = "DISPENSE_FAILED";
  bool completed = executeDispense(
    xMm, yMm, pickupZMm, cells, cellCount, sensorTimeout, &deliveredCount, &errorCode
  );
  enableDrivers(false);
  commandInProgress = false;
  printTerminal(commandId, completed ? "COMPLETED" : "FAILED", errorCode, cells, deliveredCount);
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
  Serial.println("READY firmware=SMARTVEND_UNO_V2 protocol=DISPENSE_V3");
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
