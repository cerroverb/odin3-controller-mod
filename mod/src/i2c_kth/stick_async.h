#ifndef STICK_ASYNC_H
#define STICK_ASYNC_H

void stick_read_step(void);
/* For the paths that use the stick buses themselves. */
void stick_read_finish(void);
void stick_read_blocking(void);

#endif
