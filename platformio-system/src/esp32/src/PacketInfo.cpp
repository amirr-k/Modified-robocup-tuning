#include "PacketInfo.h"
#include "hardwareControllers.h"
#include "global_vars.h"
#include "helpers.h"
#include "parsers.h"

bool PacketInfo::isPacketAvailable() {
    return packet_size > 0;
}

void PacketInfo::updateLastPacketSize() {
    last_packet_size = packet_size;
}


bool PacketInfo::isLastPacketAvailable() {
    return last_packet_size > 0;
}

void PacketInfo::updatePacketTime() {
    packet_time = micros();
}

void PacketInfo::printLastPacketSize() {
    PRINT((int)last_packet_size, " | ");
}

void PacketInfo::updatePacketSize(WiFiUDP &udp) {
    packet_size = udp.parsePacket();
}

void PacketInfo::readAllPackets(WiFiUDP &udp) {
    while (isPacketAvailable())
    {
        udp.read(commsBuffer.packet_buffer, MAX_PACKET_SIZE);
        updateLastPacketSize();
        updatePacketSize(udp);
    }
}

void PacketInfo::processLastPacket() {
    if (!isLastPacketAvailable())
    {
        return;
    }

    // First, check for a binary PID tuning packet (0x50 opcode).
    // Format (14 bytes total):
    //   [0x50][motor_id][kp float][ki float][kd float]  (little-endian floats)
    if (last_packet_size == 14 &&
        static_cast<uint8_t>(commsBuffer.packet_buffer[0]) == 0x50)
    {
        uint8_t pid_msg[15];
        pid_msg[0] = 0xCA; // UART header byte 1 (matches STM32 HEADER_BYTE_1)
        pid_msg[1] = 0xFF; // UART header byte 2 for PID tuning (HEADER_BYTE_2_PID)

        // Copy motor_id + kp + ki + kd into UART payload.
        for (int i = 0; i < 13; i++)
        {
            pid_msg[2 + i] = static_cast<uint8_t>(commsBuffer.packet_buffer[1 + i]);
        }

        robotSerial.write(pid_msg, sizeof(pid_msg));
        return;
    }

    // Otherwise, treat the packet as a text command stream.
    turnLEDOn(LED_PIN);

    updatePacketTime();
    printLastPacketSize();

    for (uint16_t i = 0; i < last_packet_size; i++)
    {
        char c = commsBuffer.packet_buffer[i];
        handleNewChar(c);
    }

    turnLEDOff(LED_PIN);
}

void PacketInfo::resetLastPacketSize() {
    last_packet_size = 0;
}

void PacketInfo::updatePacketSizeAndReadAllPackets(WiFiUDP &udp) {
    updatePacketSize(udp);
    readAllPackets(udp);
}

void PacketInfo::updatePacketSizeAndReadAllPacketsAndProcessLastPacket(WiFiUDP &udp) {
    updatePacketSizeAndReadAllPackets(udp);
    processLastPacket();
}

void PacketInfo::updatePacketSizesAndReadAllPacketsAndProcessLastPacket(WiFiUDP &udp)
{
    resetLastPacketSize();
    updatePacketSizeAndReadAllPackets(udp);
    processLastPacket();
}