class User {
  firstName: string;
  lastName: string;
  email: string;

  get fullName(): string {
    return `${this.firstName} ${this.lastName}`;
  }

  doesEmailMatch(email: string): boolean {
    return this.email === email;
  }
}
class Admin extends User {
  role = 'Admin';
  password: string;

  constructor(firstName: string, lastName: string, email: string) {
    super();
    this.firstName = firstName;
    this.lastName = lastName;
    this.email = email;
  }
}
class Guest implements User {
  firstName: string;
  lastName: string;
  email: string;
    constructor(firstName: string, lastName: string, email: string) {
    this.firstName = firstName;
    this.lastName = lastName;
    this.email = email;
  }
    get fullName(): string {
    return `${this.lastName} ${this.firstName}`;
  }
  doesEmailMatch(email: string): boolean {
    throw new Error('Method not implemented.');
  }
}
