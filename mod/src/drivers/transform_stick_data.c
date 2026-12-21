/* Raw KTH577X bytes of one stick to the stick record, name inferred from the code order */
#include "board.h"


#define BE16(bytes, i) (((bytes)[(i)] << 8) + (bytes)[(i) + 1])
#define STICK_CENTER 1024
#define STICK_SCALE 6.8f

int transform_stick_data(struct stick_record *record, int side)
{
    switch (side) {
    case SENSOR_LEFT:
        record->left_raw[0] = BE16(axis_raw_left, 0);
        record->left_raw[1] = BE16(axis_raw_left, 2);
        record->left_raw[2] = BE16(axis_raw_left, 4);
        record->left_axis[0] = (int)((float)(BE16(axis_data_left, 0) - STICK_CENTER) * STICK_SCALE);
        record->left_axis[1] = (int)((float)(BE16(axis_data_left, 2) - STICK_CENTER) * STICK_SCALE);
        break;
    case SENSOR_RIGHT:
        record->right_raw[0] = BE16(axis_raw_right, 0);
        record->right_raw[1] = BE16(axis_raw_right, 2);
        record->right_raw[2] = BE16(axis_raw_right, 4);
        record->right_axis[0] = (int)((float)(BE16(axis_data_right, 0) - STICK_CENTER) * STICK_SCALE);
        record->right_axis[1] = (int)((float)(BE16(axis_data_right, 2) - STICK_CENTER) * STICK_SCALE);
        break;
    default:
        break;
    }
    return 0;
}
